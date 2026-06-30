import json
import math
import random
import sys
import time
from pathlib import Path

import psutil
from PyQt6.QtCore import QPoint, QPointF, QTimer, Qt
from PyQt6.QtGui import QAction, QColor, QCursor, QIcon, QPainter, QPen, QPixmap, QRadialGradient, QBrush
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

try:
    import win32con
    import win32gui
except ImportError:
    win32con = None
    win32gui = None

try:
    from pynput import keyboard, mouse
except ImportError:
    keyboard = None
    mouse = None


# ─── Timing constants ─────────────────────────────────────────────────────────
STATE_DURATIONS = {
    "idle":        4_000,
    "walk":        6_000,
    "sit":         5_000,
    "sleep":       9_000,
    "coding":      6_000,
    "click_react": 1_400,
    "music":       8_000,
    "peek":          800,
    "playful":     5_000,
    "run":         7_000,
}

STATE_TICK_MS          = 1_000
ANIMATION_TICK_MS      = 140
IDLE_THRESHOLD_SECONDS = 45
WALK_MARGIN_PX         = 24
GROUND_OFFSET_PX       = 10   # leaves enough slack for the music-bounce animation's downward dip to never overflow the screen edge

# Minimum mouse movement (in pixels) after a left-click-and-hold before it
# counts as a drag rather than a click. Keeps quick clicks working for the
# click-reaction feature while still allowing press-and-drag repositioning.
DRAG_THRESHOLD_PX      = 4
PEEK_MIN_INTERVAL_S    = 30
PEEK_MAX_INTERVAL_S    = 90

# Idle speech-bubble timing — random one-liners while just standing around,
# spaced out like the existing "peek" behavior so it doesn't feel spammy.
SPEECH_MIN_INTERVAL_S  = 35
SPEECH_MAX_INTERVAL_S  = 110
SPEECH_BUBBLE_DURATION_S = 3.5

# How often to poll battery/CPU (psutil calls aren't free, especially
# cpu_percent, so this is throttled independently of the 140ms animation
# tick and the 1s state tick).
SYSTEM_POLL_INTERVAL_S = 5
BATTERY_LOW_PERCENT    = 15
CPU_HIGH_PERCENT       = 85
# CPU must stay above the threshold for this long before we show a
# reaction — a single 1-second spike (e.g. opening an app) shouldn't make
# the companion look stressed.
CPU_HIGH_SUSTAIN_S     = 12

# Throw/drop physics — applied after a drag release if the cursor was
# moving fast enough at the moment of release.
THROW_VELOCITY_SAMPLES   = 4      # how many recent mouse positions to use for velocity
THROW_MIN_SPEED_PX_S     = 250    # below this speed, just place the companion (no throw)
THROW_GRAVITY_PX_S2      = 2600   # downward acceleration while airborne
THROW_BOUNCE_DAMPING     = 0.45   # speed retained after each bounce off the floor
THROW_FRICTION_PER_S     = 0.85   # horizontal speed retained per second (air/ground drag)
THROW_MIN_BOUNCE_SPEED   = 80     # below this vertical speed, stop bouncing and settle

# Radial right-click wheel
WHEEL_RADIUS      = 70
WHEEL_ITEM_RADIUS = 26   # radius of each option bubble
WHEEL_CENTER_GAP  = 20   # empty center hole radius

# Widget size — sprite itself is 22 units wide x 52 units tall (head to feet),
# rendered at scale=2 → 44px x 104px actual pixel size.
# The widget background is fully transparent, so it can be generously sized
# without showing as a visible box. Sized to fit the right-click radial wheel
# (ring radius 70 + bubble radius 26 = 96px clearance needed on every side of
# its anchor point) without clipping.
WIDGET_W = 280
WIDGET_H = 280

# Sprite origin inside the widget (unscaled units, multiplied by scale=2 when drawn).
# The sprite's FEET sit just above the widget's bottom edge (a 6px margin,
# matching GROUND_OFFSET_PX exactly) rather than being vertically centered —
# this is what makes "the window's bottom edge sits on the screen floor" and
# "the sprite's feet are on the floor" the same thing, so floor-anchoring can
# never push the window itself off the bottom of the screen. (The old
# vertically-centered layout left ~96px of empty widget space below the
# feet, which silently pushed the window ~90px past the screen edge whenever
# anything anchored by feet position — this was the root cause of the
# companion appearing to "sink" when entering Sleep.) The wheel anchors near
# the head/hat instead of mid-torso, which still has full 96px clearance on
# all four sides at this widget size.
SPRITE_OX = 59                 # (280/4) - 11 = 59, centers sprite horizontally
SPRITE_OY = 85                 # feet land at (85+52)*2 = 274px, 6px above the widget's 280px bottom edge

# Scaled (pixel-space) y-coordinate of the sprite's feet — this now sits
# only GROUND_OFFSET_PX above WIDGET_H, so anchoring a window's position by
# this value keeps the window's bottom edge exactly on-screen (no overflow).
SPRITE_FEET_Y_PX = (SPRITE_OY + 52) * 2   # 274px

# ─── Reaction templates ───────────────────────────────────────────────────────
REACTION_EMOJIS = {
    "expressive": ["✨", "💥", "❤️", "🌟", "😍", "🎉"],
    "chill":      ["👍", "😎", "🤙", "✌️", "💯"],
    "goofy":      ["😜", "🤪", "👀", "💀", "🙃"],
    "dramatic":   ["😱", "🔥", "💔", "😭", "⚡"],
}

REACTION_SPEECH = {
    "expressive": ["wohoo!", "yasss!", "hi!", "let's go!"],
    "chill":      ["hey.", "sup.", "...cool.", "k."],
    "goofy":      ["AAAA", "wut", "bruh", ":3"],
    "dramatic":   ["NOOOOO", "THE PAIN", "wHY", "IT BURNS"],
}

# Random one-liners shown in a speech bubble while idle, just to make the
# companion feel alive rather than frozen. Kept short so they always fit
# the existing bubble width used for click reactions.
IDLE_SPEECH_LINES = [
    "just vibing",
    "you got this",
    "take a break?",
    "drink some water",
    "*stares at cursor*",
    "hmm...",
    "loading thoughts...",
    "blink if you're tired",
    "nice desktop",
    "almost lunch?",
    "stretch your back",
    "you're doing great",
]

try:
    import win32process as _win32process
except ImportError:
    _win32process = None

BROWSER_NAMES = {"chrome", "firefox", "msedge", "opera", "brave", "chromium", "vivaldi", "iexplore"}



# ─── Activity monitor ─────────────────────────────────────────────────────────
class ActivityMonitor:
    def __init__(self):
        self.last_activity = time.time()
        self.active_window = ""
        self._listeners = []
        self._start_input_listeners()

    def tick(self):
        if win32gui:
            try:
                handle = win32gui.GetForegroundWindow()
                self.active_window = win32gui.GetWindowText(handle).lower()
            except Exception:
                self.active_window = ""

    def is_idle(self):
        return time.time() - self.last_activity > IDLE_THRESHOLD_SECONDS

    def is_coding(self):
        return any(n in self.active_window for n in
                   ["visual studio code", "vscode", "pycharm", "cursor"])

    def _mark_activity(self, *args):
        self.last_activity = time.time()

    def _start_input_listeners(self):
        if keyboard:
            l = keyboard.Listener(on_press=self._mark_activity)
            l.daemon = True
            l.start()
            self._listeners.append(l)
        # Mouse tracking is handled by PixelCompanion's QTimer poll (Qt main thread)
        # so we don't start a pynput mouse listener here.


# ─── System monitor (battery / CPU) ────────────────────────────────────────────
class SystemMonitor:
    """Polls battery and CPU usage via psutil at a throttled interval (these
    calls — especially cpu_percent — aren't free, so we don't want them on
    every 140ms animation tick) and exposes simple "is something wrong?"
    flags the companion can react to with a worried/tired expression.

    Gracefully degrades to "nothing to report" on any system where a
    sensor isn't available (e.g. desktops with no battery, or if psutil
    itself fails for some reason) — system-awareness is a nice-to-have,
    never something that should crash the companion."""

    def __init__(self):
        self.battery_percent = None     # None = no battery present/detected
        self.battery_low     = False
        self.battery_plugged = True
        self.cpu_percent     = 0.0
        self.cpu_high        = False
        self._cpu_high_since = None
        self._last_poll      = 0.0
        # Prime psutil's internal CPU-percent baseline; the first real call
        # after this returns a meaningful (non-zero-by-definition) value.
        try:
            psutil.cpu_percent(interval=None)
        except Exception:
            pass

    def tick(self):
        now = time.time()
        if now - self._last_poll < SYSTEM_POLL_INTERVAL_S:
            return
        self._last_poll = now

        try:
            battery = psutil.sensors_battery()
        except Exception:
            battery = None
        if battery is None:
            self.battery_percent = None
            self.battery_low = False
        else:
            self.battery_percent = battery.percent
            self.battery_plugged = battery.power_plugged
            self.battery_low = (battery.percent <= BATTERY_LOW_PERCENT
                                 and not battery.power_plugged)

        try:
            # Non-blocking: returns usage since the previous call rather
            # than sleeping to measure, which keeps this tick cheap.
            self.cpu_percent = psutil.cpu_percent(interval=None)
        except Exception:
            self.cpu_percent = 0.0

        if self.cpu_percent >= CPU_HIGH_PERCENT:
            if self._cpu_high_since is None:
                self._cpu_high_since = now
            self.cpu_high = (now - self._cpu_high_since) >= CPU_HIGH_SUSTAIN_S
        else:
            self._cpu_high_since = None
            self.cpu_high = False


# ─── Companion widget ─────────────────────────────────────────────────────────
class PixelCompanion(QWidget):
    def __init__(self, config: dict):
        super().__init__()
        self.config   = config
        self.traits   = config.get("traits", {})
        self.behavior = config.get("behavior", {})
        self.monitor  = ActivityMonitor()
        self.system   = SystemMonitor()

        self.state            = "idle"
        self.prev_state       = "idle"
        self.frame            = 0
        self.direction        = 1
        self.state_entered_at = time.time()

        # Left-click-and-hold drag-to-move support. `dragging` is only set
        # true once the mouse has moved past DRAG_THRESHOLD_PX from the
        # press point, so a plain click still triggers a click reaction
        # instead of being swallowed as a zero-distance drag.
        self.dragging         = False
        self._press_global    = None   # QPoint, global screen-space at press time
        self._drag_offset     = QPoint(0, 0)   # cursor offset from window top-left at drag start

        # Recent (timestamp, global_pos) samples taken while dragging, used
        # to estimate release velocity for the throw/drop physics below.
        self._drag_samples = []

        # Throw/bounce physics — active for a moment after a fast drag
        # release, then cleared once the companion settles on the floor.
        self.throwing      = False
        self._throw_vx     = 0.0   # px/sec, horizontal
        self._throw_vy     = 0.0   # px/sec, positive = downward
        self._throw_pos_x  = 0.0   # float sub-pixel position (self.move() only takes ints)
        self._throw_pos_y  = 0.0
        self._throw_last_t = 0.0

        self.reaction_emoji = ""
        self.speech_text    = ""
        # True while the visible bubble is an idle one-liner rather than a
        # click reaction — the two share the same bubble-drawing code but
        # have different durations/positions in the state machine.
        self._idle_speech_active = False
        self._idle_speech_until  = 0.0

        self._next_peek_at  = time.time() + random.uniform(
            PEEK_MIN_INTERVAL_S, PEEK_MAX_INTERVAL_S)
        self._next_speech_at = time.time() + random.uniform(
            SPEECH_MIN_INTERVAL_S, SPEECH_MAX_INTERVAL_S)

        self.music_beat       = 0
        self.music_beat_timer = 0

        # Manual override — set via right-click radial wheel.
        # When not None, auto state-machine is paused and this state is forced.
        self.manual_override = None   # "sleep" | "music" | "walk" | None (auto)

        # Position locked when an in-place override (music/playful) is activated —
        # keeps the companion bouncing around *where the user clicked*, not at
        # the screen floor. Walk/run still roam freely; sleep stays wherever it is.
        self.locked_pos = None   # QPoint or None

        # Radial wheel state
        self.wheel_open    = False
        self.wheel_center  = QPoint(0, 0)
        self.wheel_hover   = None   # which option index is hovered
        self.wheel_options = [
            {"id": "sleep",   "label": "Sleep",   "emoji": "😴"},
            {"id": "music",   "label": "Vibe",    "emoji": "🎵"},
            {"id": "walk",    "label": "Walk",    "emoji": "🚶"},
            {"id": "playful", "label": "Playful", "emoji": "🎉"},
            {"id": "run",     "label": "Run",     "emoji": "🏃"},
            {"id": "focus",   "label": "Focus",   "emoji": "🎯"},
        ]

        # Sleep breathing / arm twitch animation phase
        self.sleep_phase = 0.0

        # Sleep drop animation state
        self.sleep_anim_phase      = None
        self._sleep_drop_y         = 0.0
        self._sleep_drop_vy        = 0.0
        self._sleep_origin_y       = 0
        self._sleep_peek_x         = 0
        self._mouse_moved_in_sleep = False
        # Sleep extras
        self._speed_lines          = []
        self._sleep_peek_count     = 0
        self._deep_sleep           = False
        self._deep_sleep_timer     = 0.0
        self._sleep_talk_timer     = 0.0
        self._sleep_talk_text      = ""
        self._sleep_talk_show      = False
        self._annoyed              = False
        self._annoyed_until        = 0.0
        self._combo_clicks         = 0
        self._combo_reset_at       = 0.0
        # Productivity
        self._focus_mode           = False
        self._pomo_active          = False
        self._pomo_work_mins       = 25
        self._pomo_break_mins      = 5
        self._pomo_phase           = "work"
        self._pomo_elapsed         = 0.0
        self._pomo_session         = 0
        self._todo_text            = ""
        self._todo_active          = False

        # Widen widget further so the radial wheel (which extends beyond the
        # sprite) is never clipped by the window bounds.
        self.setMouseTracking(True)

        self.setFixedSize(WIDGET_W, WIDGET_H)

        screen_rect = self._screen_geometry()
        start_x = screen_rect.left() + 120
        # Anchor the sprite's feet (not the widget's bottom edge) to the
        # screen floor — the widget is taller than the sprite to leave room
        # for the radial wheel above/below, so we offset for that gap.
        start_y = screen_rect.bottom() - SPRITE_FEET_Y_PX - GROUND_OFFSET_PX
        self.move(start_x, start_y)

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._enable_click_through()

        self.animation_timer = QTimer(self)
        self.animation_timer.timeout.connect(self._animate)
        self.animation_timer.start(ANIMATION_TICK_MS)

        self.state_timer = QTimer(self)
        self.state_timer.timeout.connect(self._choose_state)
        self.state_timer.start(STATE_TICK_MS)

        # Qt-native global mouse poll — runs on main thread, works with pythonw
        self._last_mouse_pos = QCursor.pos()
        self._mouse_poll_timer = QTimer(self)
        self._mouse_poll_timer.timeout.connect(self._poll_mouse)
        self._mouse_poll_timer.start(150)   # check every 150ms

    def _screen_geometry(self):
        screen = self.screen() or QApplication.primaryScreen()
        return screen.availableGeometry() if screen else self.geometry()

    def _enable_click_through(self):
        if not win32gui or not win32con:
            return
        hwnd  = int(self.winId())
        style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        style |= win32con.WS_EX_LAYERED
        style &= ~win32con.WS_EX_TRANSPARENT   # keep clicks enabled
        win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)

    def _set_state(self, new_state: str):
        if new_state == self.state:
            return
        old_state             = self.state
        self.state            = new_state
        self.frame            = 0
        self.state_entered_at = time.time()

        # Entering sleep → start drop animation
        if new_state == "sleep" and old_state != "sleep":
            self._start_sleep_drop()
            return  # skip clamp; drop will handle positioning

        # Leaving sleep → reset sleep anim state
        if old_state == "sleep":
            self.sleep_anim_phase = None
            self._mouse_moved_in_sleep = False
            self.show()

        if not self.dragging:
            self._clamp_to_screen()

    def _clamp_to_screen(self):
        """Keep the window fully within the screen's available area,
        without forcing any particular vertical position — just prevents
        it from drifting off the top/bottom/left/right edges."""
        screen_rect = self._screen_geometry()
        min_x, max_x = screen_rect.left(), screen_rect.right()  - WIDGET_W
        min_y, max_y = screen_rect.top(),  screen_rect.bottom() - WIDGET_H
        target_x = max(min_x, min(self.x(), max_x))
        target_y = max(min_y, min(self.y(), max_y))
        if (target_x, target_y) != (self.x(), self.y()):
            self.move(target_x, target_y)

    def _start_sleep_drop(self):
        """Drop off screen when entering sleep."""
        self._sleep_origin_y       = self.y()
        self._sleep_drop_y         = float(self.y())
        self._sleep_drop_vy        = 0.0
        self.sleep_anim_phase      = "dropping"
        self._mouse_moved_in_sleep = False
        self._speed_lines          = []
        self._sleep_peek_count     = 0
        self._deep_sleep           = False
        self._deep_sleep_timer     = 0.0
        self._sleep_talk_timer     = 10.0
        self._sleep_talk_show      = False
        self.show()

    def _tick_sleep_drop(self):
        """Animation tick for all sleep sub-phases."""
        import math, random
        sr               = self._screen_geometry()
        hidden_threshold = float(sr.bottom()) + 10
        dt               = ANIMATION_TICK_MS / 1000.0

        if self.sleep_anim_phase == "dropping":
            self._sleep_drop_vy += 5.0
            self._sleep_drop_y  += self._sleep_drop_vy
            # Speed lines (blue dashes)
            if len(self._speed_lines) < 14:
                for _ in range(2):
                    self._speed_lines.append([
                        self.x() + random.randint(4, WIDGET_W - 8),
                        int(self._sleep_drop_y) - random.randint(0, 24),
                        random.randint(8, 20)
                    ])
            self.move(self.x(), int(self._sleep_drop_y))
            self.update()
            if self._sleep_drop_y >= hidden_threshold:
                self.sleep_anim_phase = "hidden"
                self._speed_lines     = []
                self.hide()

        elif self.sleep_anim_phase == "hidden":
            # Deep sleep counter
            self._deep_sleep_timer += dt
            if self._deep_sleep_timer >= 600:
                self._deep_sleep = True
            # Sleep talk timer
            self._sleep_talk_timer -= dt
            if self._sleep_talk_timer <= 0:
                TALKS = [
                    "more pixels...", "no more bugs...", "git push...",
                    "ctrl+z...", "just one more line...", "stack overflow...",
                    "why wont it work...", "segfault...", "null pointer...",
                    "infinite loop zzz", "deploy on friday...", "merge conflict...",
                ]
                self._sleep_talk_text  = random.choice(TALKS)
                self._sleep_talk_show  = True
                self._sleep_talk_timer = random.uniform(12, 22)
                QTimer.singleShot(3200, self._hide_sleep_talk)

        elif self.sleep_anim_phase == "peeking":
            peek_y   = sr.bottom() - int(WIDGET_H * 0.42)
            target_x = max(sr.left(), min(self._sleep_peek_x - WIDGET_W // 2,
                                          sr.right() - WIDGET_W))
            self.move(target_x, peek_y)
            self.show()
            self.update()

        elif self.sleep_anim_phase == "rising":
            target_y  = int(self._sleep_origin_y)
            current_y = self.y()
            dist      = abs(target_y - current_y)
            step      = max(8, dist // 4)
            new_y     = current_y - step
            if new_y <= target_y:
                new_y                      = target_y
                self.sleep_anim_phase      = None
                self.state                 = "idle"
                self.manual_override       = None
                self._mouse_moved_in_sleep = False
                self._deep_sleep           = False
                self._deep_sleep_timer     = 0.0
                self._sleep_peek_count     = 0
                self.monitor.last_activity = time.time()
            self.move(self.x(), new_y)
            self.show()
            self.update()

    def _hide_sleep_talk(self):
        self._sleep_talk_show = False

    def _poll_mouse(self):
        """Qt-native global mouse poll — runs on main thread, works with pythonw."""
        pos = QCursor.pos()
        if pos != self._last_mouse_pos:
            self._last_mouse_pos = pos
            self.monitor._mark_activity()
            if self.sleep_anim_phase == "hidden":
                self._sleep_peek_x  = pos.x()
                self._sleep_peek_count += 1
                self.sleep_anim_phase   = "peeking"
                if self._deep_sleep and self._sleep_peek_count <= 2:
                    QTimer.singleShot(1100, self._deep_sleep_resubmerge)
                else:
                    QTimer.singleShot(900, self._begin_rise_from_peek)

    def _deep_sleep_resubmerge(self):
        """Deep sleep: peek briefly then go back under."""
        if self.sleep_anim_phase == "peeking":
            self.sleep_anim_phase = "hidden"
            self.hide()

    def _begin_rise_from_peek(self):
        """Peek → rise."""
        if self.sleep_anim_phase == "peeking":
            self.sleep_anim_phase = "rising"
            self._sleep_drop_vy   = 0.0

    def sleep_combo_click(self):
        """5 rapid clicks while peeking = annoyed forceful wake."""
        now = time.time()
        if now - self._combo_reset_at > 1.5:
            self._combo_clicks   = 0
            self._combo_reset_at = now
        self._combo_clicks += 1
        if self._combo_clicks >= 5:
            self._combo_clicks    = 0
            self._annoyed         = True
            self._annoyed_until   = time.time() + 4.0
            self.sleep_anim_phase = "rising"
            self.speech_text      = "ZZZ... HUH?! 😤"
            self._idle_speech_active = True
            self._idle_speech_until  = time.time() + 3.5

    # ── state machine ─────────────────────────────────────────────────────────
    # ── Productivity ──────────────────────────────────────────────────────────

    def _start_focus_mode(self):
        self._focus_mode     = True
        self.manual_override = "focus"
        self.locked_pos      = QPoint(self.x(), self.y())
        self._set_state("idle")
        self._pomo_active    = True
        self._pomo_phase     = "work"
        self._pomo_elapsed   = 0.0
        self.speech_text     = "Focus mode ON 🎯"
        self._idle_speech_active = True
        self._idle_speech_until  = time.time() + 2.5
        if not hasattr(self, "_pomo_timer"):
            self._pomo_timer = QTimer(self)
            self._pomo_timer.timeout.connect(self._tick_pomo)
        self._pomo_timer.start(1000)

    def _stop_focus_mode(self):
        self._focus_mode     = False
        self._pomo_active    = False
        self.manual_override = None
        self.locked_pos      = None
        if hasattr(self, "_pomo_timer"):
            self._pomo_timer.stop()
        self.speech_text     = f"Done! {self._pomo_session} sessions 🎉"
        self._idle_speech_active = True
        self._idle_speech_until  = time.time() + 3.0
        self._set_state("playful")

    def _tick_pomo(self):
        if not self._pomo_active:
            return
        self._pomo_elapsed += 1.0
        work_s  = self._pomo_work_mins  * 60
        break_s = self._pomo_break_mins * 60
        if self._pomo_phase == "work" and self._pomo_elapsed >= work_s:
            self._pomo_phase     = "break"
            self._pomo_elapsed   = 0.0
            self._pomo_session  += 1
            self.speech_text     = f"Session {self._pomo_session} done! Rest 🛋️"
            self._idle_speech_active = True
            self._idle_speech_until  = time.time() + 4.0
            self._set_state("playful")
            QTimer.singleShot(5000, lambda: self._set_state("idle") if self._focus_mode else None)
        elif self._pomo_phase == "break" and self._pomo_elapsed >= break_s:
            self._pomo_phase   = "work"
            self._pomo_elapsed = 0.0
            self.speech_text   = "Back to work! 💪"
            self._idle_speech_active = True
            self._idle_speech_until  = time.time() + 2.5
            self._set_state("idle")
        remaining = (work_s if self._pomo_phase == "work" else break_s) - self._pomo_elapsed
        if remaining == 300:
            self.speech_text = "5 min left! ⏰"
            self._idle_speech_active = True
            self._idle_speech_until  = time.time() + 2.5
        self.update()

    def _pomo_progress(self):
        if not self._pomo_active:
            return None, 0.0
        total = (self._pomo_work_mins if self._pomo_phase == "work" else self._pomo_break_mins) * 60
        return self._pomo_phase, min(1.0, self._pomo_elapsed / total)

    def _pomo_remaining_str(self):
        total = (self._pomo_work_mins if self._pomo_phase == "work" else self._pomo_break_mins) * 60
        rem   = max(0, int(total - self._pomo_elapsed))
        return f"{rem // 60:02d}:{rem % 60:02d}"

    def set_todo(self, text: str):
        self._todo_text   = text[:20]
        self._todo_active = bool(text)

    def _choose_state(self):
        self.monitor.tick()
        self.system.tick()

        # While the user is actively dragging the companion, or it's mid-air
        # from a throw, the auto state-machine is fully paused — no state
        # changes, no manual override re-triggering, nothing should fight
        # the drag or the bounce physics.
        if self.dragging or self.throwing:
            return

        # Manual override from the radial wheel takes top priority — pause
        # the auto state-machine entirely while it's active.
        if self.manual_override == "sleep":
            if self.state != "sleep":
                self._set_state("sleep")
            return
        if self.manual_override == "music":
            if self.state != "music":
                self._set_state("music")
            return
        if self.manual_override == "walk":
            # Forces normal walking and blocks idle-sleep auto-trigger,
            # acting as the "wake up / get moving" button.
            if self.state != "walk":
                self._set_state("walk")
            return
        if self.manual_override == "playful":
            if self.state != "playful":
                self._set_state("playful")
            return
        if self.manual_override == "run":
            if self.state != "run":
                self._set_state("run")
            return
        if self.manual_override == "focus":
            if self.state not in ("idle", "playful"):
                self._set_state("idle")
            return

        if self.state in ("click_react", "peek"):
            elapsed_ms = (time.time() - self.state_entered_at) * 1000
            if elapsed_ms < STATE_DURATIONS[self.state]:
                return
            self._set_state(self.prev_state)
            return

        if self.behavior.get("idleSleep", True) and self.monitor.is_idle():
            self._set_state("sleep")
            return
        if self.state == "sleep":
            # Don't interrupt sleep while drop/peek/rise animation is running —
            # let it complete fully before handing back to idle
            if self.sleep_anim_phase is not None:
                return
            if not self.monitor.is_idle():
                self._set_state("idle")
            return

        if self.monitor.is_coding():
            self._set_state("coding")
            return

        if (self.behavior.get("idlePeek", True)
                and self.state in ("idle", "sit")
                and time.time() >= self._next_peek_at):
            self.prev_state    = self.state
            self._next_peek_at = time.time() + random.uniform(
                PEEK_MIN_INTERVAL_S, PEEK_MAX_INTERVAL_S)
            self._set_state("peek")
            return

        # Random idle speech bubble — a lightweight overlay (doesn't change
        # `self.state`) so it layers on top of idle/sit naturally without
        # interfering with the rest of the state machine. Skipped while a
        # click-reaction bubble is already showing so the two never overlap.
        if (self.behavior.get("idleSpeech", True)
                and self.state in ("idle", "sit")
                and self.state != "click_react"
                and not self._idle_speech_active
                and time.time() >= self._next_speech_at):
            self._trigger_idle_speech()

        elapsed_ms   = (time.time() - self.state_entered_at) * 1000
        min_duration = STATE_DURATIONS.get(self.state, 4_000)
        if elapsed_ms < min_duration:
            return

        next_state = {
            "idle":    "walk",
            "walk":    "sit",
            "sit":     "idle",
            "coding":  "idle",
            "playful": "idle",
            "run":     "idle",
        }.get(self.state, "idle")
        self._set_state(next_state)

    # ── mouse interaction ────────────────────────────────────────────────────
    def _sprite_center_point(self):
        """Pixel-space (scaled) anchor point for the radial wheel — the
        sprite's head/hat area. Anchored here (rather than mid-torso)
        because the sprite's feet now sit close to the widget's bottom edge
        (see SPRITE_OY), so anchoring higher up keeps the wheel's required
        96px clearance available on all four sides without clipping."""
        scale = 2
        cx = (SPRITE_OX + 11) * scale
        cy = (SPRITE_OY + 6) * scale
        return QPoint(cx, cy)

    def mousePressEvent(self, event):
        if self.state == "sleep":
            self.sleep_combo_click()
        if event.button() == Qt.MouseButton.RightButton:
            if self.wheel_open:
                self._close_wheel()
            else:
                self._open_wheel()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            if self.wheel_open:
                self._handle_wheel_click(event.position().toPoint())
                return

            # Record press position but don't decide yet whether this is a
            # click or a drag — that's resolved on move (past threshold) or
            # on release (still under threshold = click reaction).
            self._press_global = event.globalPosition().toPoint()
            self._drag_offset  = event.position().toPoint()
            self.dragging      = False

    def mouseMoveEvent(self, event):
        if self.wheel_open:
            self.wheel_hover = self._wheel_index_at(event.position().toPoint())
            self.update()
            return

        if self._press_global is None:
            return  # left button isn't held down

        current_global = event.globalPosition().toPoint()

        if not self.dragging:
            moved = (current_global - self._press_global).manhattanLength()
            if moved < DRAG_THRESHOLD_PX:
                return
            # Crossed the threshold — this is now a drag, not a click.
            self.dragging = True
            # Dragging takes full manual control of position. Clear any
            # active manual_override (Sleep/Vibe/Walk from the radial
            # wheel) and switch out of auto-moving states (walk's left-
            # right pacing, music's vertical bounce) so nothing fights the
            # drag or snaps the companion back to its old spot afterward.
            self.manual_override = None
            if self.state in ("walk", "music", "sleep"):
                self._set_state("idle")

        # Move the window so the cursor stays at the same offset within it
        # that it had when the drag started — works anywhere on screen,
        # across the full available desktop area.
        new_top_left = current_global - self._drag_offset
        screen_rect  = self._screen_geometry()
        clamped_x = max(screen_rect.left(), min(new_top_left.x(), screen_rect.right() - WIDGET_W))
        clamped_y = max(screen_rect.top(),  min(new_top_left.y(), screen_rect.bottom() - WIDGET_H))
        self.move(clamped_x, clamped_y)

        # Record a (time, position) sample for release-velocity estimation.
        # Keeping only the last few samples means the velocity reflects how
        # fast the cursor was moving right before release, not an average
        # over the whole drag (which could include a slow start).
        self._drag_samples.append((time.time(), QPoint(clamped_x, clamped_y)))
        if len(self._drag_samples) > THROW_VELOCITY_SAMPLES:
            self._drag_samples.pop(0)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return

        was_dragging = self.dragging

        self.dragging      = False
        self._press_global = None

        if was_dragging:
            self._maybe_start_throw()
            self._drag_samples = []
            # If user dragged while an in-place override is active, re-anchor
            # to the new drop position so the animation continues in-place there.
            if self.manual_override in ("music", "playful"):
                self.locked_pos = QPoint(self.x(), self.y())
        elif not self.wheel_open:
            # Released without ever crossing the drag threshold = a click.
            self._trigger_click_reaction()

    def _maybe_start_throw(self):
        """Estimates the cursor's velocity at the moment of release from
        the last few drag samples, and — if it was moving fast enough —
        launches the companion with that velocity into the throw/bounce
        physics simulation. A slow release just leaves the companion
        exactly where it was placed (free placement, no physics)."""
        if len(self._drag_samples) < 2:
            return

        t0, p0 = self._drag_samples[0]
        t1, p1 = self._drag_samples[-1]
        dt = t1 - t0
        if dt <= 0:
            return

        vx = (p1.x() - p0.x()) / dt
        vy = (p1.y() - p0.y()) / dt
        speed = math.hypot(vx, vy)
        if speed < THROW_MIN_SPEED_PX_S:
            return

        self.throwing      = True
        self._throw_vx     = vx
        self._throw_vy     = vy
        self._throw_pos_x  = float(self.x())
        self._throw_pos_y  = float(self.y())
        self._throw_last_t = time.time()
        # Throw physics takes over position updates until the companion
        # settles, so it shouldn't fight the normal idle/walk state — drop
        # into idle for the duration, same as a regular drag does.
        if self.state in ("walk", "music", "sleep"):
            self._set_state("idle")

    def _open_wheel(self):
        self.wheel_open   = True
        self.wheel_center = self._sprite_center_point()
        self.wheel_hover  = None
        self.update()

    def _close_wheel(self):
        self.wheel_open  = False
        self.wheel_hover = None
        self.update()

    def _wheel_index_at(self, pos: QPoint):
        """Return which wheel option the given point is hovering, or None."""
        n = len(self.wheel_options)
        for i in range(n):
            angle = (2 * math.pi / n) * i - math.pi / 2  # start at top
            item_x = self.wheel_center.x() + WHEEL_RADIUS * math.cos(angle)
            item_y = self.wheel_center.y() + WHEEL_RADIUS * math.sin(angle)
            dx = pos.x() - item_x
            dy = pos.y() - item_y
            if (dx * dx + dy * dy) ** 0.5 <= WHEEL_ITEM_RADIUS:
                return i
        return None

    def _handle_wheel_click(self, pos: QPoint):
        idx = self._wheel_index_at(pos)
        if idx is not None:
            choice = self.wheel_options[idx]["id"]
            self._apply_wheel_choice(choice)
        self._close_wheel()

    def _apply_wheel_choice(self, choice: str):
        # Clicking the already-active option again clears the override and
        # hands control back to the automatic state-machine.
        if self.manual_override == choice:
            self.manual_override = None
            self.locked_pos = None
            self._set_state("idle")
            return

        if choice == "sleep":
            self.manual_override = "sleep"
            self.locked_pos = None   # sleep uses its own clamp logic
            self._set_state("sleep")
        elif choice == "music":
            self.manual_override = "music"
            self.locked_pos = QPoint(self.x(), self.y())   # vibe in-place
            self._set_state("music")
        elif choice == "walk":
            self.manual_override = "walk"
            self.locked_pos = None   # walk roams freely
            self._set_state("walk")
        elif choice == "playful":
            self.manual_override = "playful"
            self.locked_pos = QPoint(self.x(), self.y())   # hop in-place
            self._set_state("playful")
        elif choice == "run":
            self.manual_override = "run"
            self.locked_pos = None
            self._set_state("run")
        elif choice == "focus":
            if self._focus_mode:
                self._stop_focus_mode()
            else:
                self._start_focus_mode()

    def _trigger_click_reaction(self):
        if not self.behavior.get("clickReaction", True):
            return
        if self.state in ("sleep", "music", "walk") and self.manual_override:
            return  # don't interrupt a manually-locked state with a click reaction
        template = self.behavior.get("reactionTemplate", "expressive")
        self.reaction_emoji = random.choice(
            REACTION_EMOJIS.get(template, REACTION_EMOJIS["expressive"]))
        self.speech_text = random.choice(
            REACTION_SPEECH.get(template, REACTION_SPEECH["expressive"]))
        self._idle_speech_active = False  # a click always takes priority over an idle bubble
        self.prev_state = self.state if self.state not in ("click_react", "peek") else self.prev_state
        self._set_state("click_react")

    def _trigger_idle_speech(self):
        """Shows a random one-liner in the same speech-bubble UI used for
        click reactions, but without changing state — the companion just
        keeps idling/sitting while the bubble is visible. Self-clears after
        SPEECH_BUBBLE_DURATION_S via _animate()."""
        self.speech_text         = random.choice(IDLE_SPEECH_LINES)
        self.reaction_emoji      = ""   # idle bubbles are text-only, no emoji
        self._idle_speech_active = True
        self._idle_speech_until  = time.time() + SPEECH_BUBBLE_DURATION_S
        self._next_speech_at     = time.time() + random.uniform(
            SPEECH_MIN_INTERVAL_S, SPEECH_MAX_INTERVAL_S)

    # ── animation tick ────────────────────────────────────────────────────────
    def _animate(self):
        self.frame = (self.frame + 1) % 8

        if self._idle_speech_active and time.time() >= self._idle_speech_until:
            self._idle_speech_active = False
            self.speech_text = ""

        if self.state == "music":
            self.music_beat_timer += ANIMATION_TICK_MS
            if self.music_beat_timer >= 350:
                self.music_beat_timer = 0
                self.music_beat = (self.music_beat + 1) % 4

        if self.state == "sleep":
            self.sleep_phase += ANIMATION_TICK_MS / 1000.0
            if self.sleep_anim_phase is not None:
                self._tick_sleep_drop()

        if self.throwing:
            self._tick_throw_physics()

        # Pause walking/bouncing movement while the radial wheel is open, or
        # while the user is dragging, so neither fights the cursor / wheel.
        if not self.wheel_open and not self.dragging and not self.throwing:
            if self.state == "walk":
                screen_rect = self._screen_geometry()
                left_bound  = screen_rect.left()  + WALK_MARGIN_PX
                right_bound = screen_rect.right() - WIDGET_W - WALK_MARGIN_PX
                self.move(self.pos() + QPoint(2 * self.direction, 0))
                if self.x() <= left_bound:
                    self.direction = 1
                    self.move(left_bound, self.y())
                elif self.x() >= right_bound:
                    self.direction = -1
                    self.move(right_bound, self.y())

            if self.state == "run":
                screen_rect = self._screen_geometry()
                left_bound  = screen_rect.left()  + WALK_MARGIN_PX
                right_bound = screen_rect.right() - WIDGET_W - WALK_MARGIN_PX
                self.move(self.pos() + QPoint(5 * self.direction, 0))
                if self.x() <= left_bound:
                    self.direction = 1
                    self.move(left_bound, self.y())
                elif self.x() >= right_bound:
                    self.direction = -1
                    self.move(right_bound, self.y())

            if self.state == "playful":
                # Hop in-place: small left-right sway + vertical bounce,
                # anchored to where the companion was when Playful was activated.
                anchor_x = self.locked_pos.x() if self.locked_pos else self.x()
                anchor_y = self.locked_pos.y() if self.locked_pos else (
                    self._screen_geometry().bottom() - SPRITE_FEET_Y_PX - GROUND_OFFSET_PX
                )
                sway  = int(math.sin(self.frame / 2 * math.pi) * 6)
                hop_y = int(-abs(math.sin(self.frame / 4 * math.pi)) * 10)
                self.move(anchor_x + sway, anchor_y + hop_y)

            if self.state == "music":
                # Bounce vertically around wherever the companion currently is
                # (locked_pos was saved when the user activated Vibe from the wheel).
                bounce   = int(math.sin(self.frame / 8 * math.pi * 2) * 4)
                anchor_y = self.locked_pos.y() if self.locked_pos else (
                    self._screen_geometry().bottom() - SPRITE_FEET_Y_PX - GROUND_OFFSET_PX
                )
                self.move(self.x(), anchor_y + bounce)

        self.update()

    def _tick_throw_physics(self):
        """Simple gravity + floor-bounce simulation, run every animation
        tick while self.throwing is True. Horizontal speed decays via
        friction; vertical speed accumulates gravity and loses energy on
        each bounce off the floor, until it's slow enough to just settle."""
        now = time.time()
        dt  = min(now - self._throw_last_t, 0.05)  # clamp dt so a stutter/lag spike can't launch it off-screen
        self._throw_last_t = now

        screen_rect = self._screen_geometry()
        floor_y     = screen_rect.bottom() - SPRITE_FEET_Y_PX - GROUND_OFFSET_PX
        top_bound   = screen_rect.top()
        left_bound  = screen_rect.left()
        right_bound = screen_rect.right() - WIDGET_W

        self._throw_vy += THROW_GRAVITY_PX_S2 * dt
        # Friction applied as a per-second decay rate, scaled to this tick's dt.
        self._throw_vx *= THROW_FRICTION_PER_S ** dt

        self._throw_pos_x += self._throw_vx * dt
        self._throw_pos_y += self._throw_vy * dt

        # Bounce off the top of the screen too — an upward flick shouldn't
        # be able to launch the companion above the visible desktop area.
        if self._throw_pos_y <= top_bound:
            self._throw_pos_y = top_bound
            self._throw_vy = abs(self._throw_vy) * THROW_BOUNCE_DAMPING

        bounced = False
        if self._throw_pos_y >= floor_y:
            self._throw_pos_y = floor_y
            if abs(self._throw_vy) > THROW_MIN_BOUNCE_SPEED:
                self._throw_vy = -self._throw_vy * THROW_BOUNCE_DAMPING
                bounced = True
            else:
                # Too slow to bounce meaningfully — settle right here rather
                # than zeroing vy and waiting for a "is it basically zero?"
                # check next tick, which could oscillate indefinitely right
                # around the bounce threshold (gravity nudges vy back up
                # just enough to bounce again at the same marginal speed).
                self._throw_vy = 0.0
                self._throw_vx = 0.0
                self.move(int(self._throw_pos_x), int(self._throw_pos_y))
                self.throwing = False
                return

        if self._throw_pos_x <= left_bound:
            self._throw_pos_x = left_bound
            self._throw_vx = -self._throw_vx * THROW_BOUNCE_DAMPING
        elif self._throw_pos_x >= right_bound:
            self._throw_pos_x = right_bound
            self._throw_vx = -self._throw_vx * THROW_BOUNCE_DAMPING

        self.move(int(self._throw_pos_x), int(self._throw_pos_y))

        # Still airborne or mid-bounce, but check if it's lingering near the
        # floor with negligible horizontal drift too (covers the case where
        # it never quite "bounces" again because horizontal motion alone
        # kept the loop going in some edge case).
        at_floor = self._throw_pos_y >= floor_y - 0.5
        if at_floor and not bounced and abs(self._throw_vx) < 20:
            self.throwing  = False
            self._throw_vx = 0.0
            self._throw_vy = 0.0

    # ── painting ──────────────────────────────────────────────────────────────
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        scale  = 2
        colors = self._colors()

        # ── SLEEP ─────────────────────────────────────────────────────────────────
        if self.state == "sleep":
            if self.sleep_anim_phase == "peeking":
                self._draw_sleep_peek(painter, colors, scale)
                if self.wheel_open:
                    self._draw_wheel(painter, colors)
                return
            elif self.sleep_anim_phase == "hidden":
                return
            # dropping / rising — normal standing sprite + speed lines + zzz
            if self.sleep_anim_phase == "dropping":
                pen = QPen(QColor("#54a7ff"), 2)
                painter.setPen(pen)
                for (lx, ly, ln) in getattr(self, "_speed_lines", []):
                    wx = lx - self.x()
                    wy = ly - self.y()
                    if 0 <= wx < WIDGET_W:
                        painter.drawLine(wx, wy, wx, wy + ln)
                # Zzz trail
                painter.setPen(QColor(colors["ink"]))
                fz = painter.font(); fz.setPointSize(6); fz.setBold(True)
                painter.setFont(fz)
                painter.drawText(WIDGET_W // 2,      6, "z")
                painter.drawText(WIDGET_W // 2 + 6,  2, "Z")

        # ── Normal vertical sprite ─────────────────────────────────────────────
        if self.state == "run":
            bob = 2 if self.frame % 2 == 0 else -1
        elif self.state == "playful":
            bob = int(-abs(math.sin(self.frame / 4 * math.pi)) * 5)
        elif self.frame % 4 in [1, 2] and self.state in ("walk", "coding", "music"):
            bob = 1
        else:
            bob = 0
        if self.state == "click_react":
            elapsed = time.time() - self.state_entered_at
            bob = int(-5 * math.sin(elapsed * math.pi / 0.5)) if elapsed < 0.5 else 0

        ox = SPRITE_OX
        oy = SPRITE_OY + bob

        # Hat
        hat = self.behavior.get("hat", "none")
        if hat == "cap":
            self._rect(painter, ox + 2, oy - 8, 20, 6, colors["hat"], scale)
            self._rect(painter, ox + 2, oy - 3, 20, 3, colors["ink"], scale)
        elif hat == "beanie":
            self._rect(painter, ox + 4, oy - 9, 16, 8, colors["hat"], scale)
            self._rect(painter, ox + 10, oy - 12, 4, 4, colors["hat_accent"], scale)
        elif hat == "crown":
            for cx, cw in [(4, 3), (9, 3), (17, 3)]:
                self._rect(painter, ox + cx, oy - 12, cw, 5, "#f8c14a", scale)
            self._rect(painter, ox + 4, oy - 8, 16, 3, "#f8c14a", scale)

        if self.behavior.get("scarf"):
            self._rect(painter, ox + 4, oy + 32, 16, 4, colors["hat"], scale)

        # Head
        self._rect(painter, ox + 8, oy + 18, 8, 16, colors["skin"], scale)
        self._rect(painter, ox + 4, oy + 8,  16, 14, colors["skin"], scale)
        # Forehead highlight (top-left of face = light source)
        self._rect(painter, ox + 5, oy + 9,  4, 3, colors["skin_hi"], scale)
        self._rect(painter, ox + 2, oy + 6,  20, 8,  colors["hair"], scale)
        # Hair highlight stripe
        self._rect(painter, ox + 5, oy + 6,  6, 2, colors["hair_hi"], scale)

        # Outfit
        if self.state == "music":
            beat_colors  = ["#ff6b6b", "#ffd93d", "#6bcb77", "#4d96ff"]
            outfit_color = beat_colors[self.music_beat % 4]
        else:
            outfit_color = colors["outfit"]
        self._rect(painter, ox + 4, oy + 24, 16, 18, outfit_color, scale)
        # Outfit highlight on left shoulder area
        outfit_hi = QColor(outfit_color).lighter(130).name()
        outfit_sh = QColor(outfit_color).darker(120).name()
        self._rect(painter, ox + 5, oy + 25, 4, 3, outfit_hi, scale)
        # Outfit shadow on right/bottom
        self._rect(painter, ox + 16, oy + 30, 3, 10, outfit_sh, scale)

        if self.behavior.get("cape"):
            self._rect(painter, ox + 2, oy + 26, 20, 18, colors["cape"], scale)
        if self.behavior.get("badge"):
            self._rect(painter, ox + 16, oy + 28, 4, 4, "#f8c14a", scale)

        # Arms — drawn as a short sleeve (outfit-colored upper arm) plus a
        # clearly visible rounded hand at the end, so they read as actual
        # arms+hands rather than thin skin-colored sticks.
        if self.state == "music":
            # Both arms raised and swinging side to side for a dance look
            swing = int(5 * math.sin(time.time() * 6))
            self._draw_arm(painter, ox - 4 + swing,  oy + 20, -1, 16, outfit_color, colors, scale)
            self._draw_arm(painter, ox + 21 - swing, oy + 20,  1, 16, outfit_color, colors, scale)
        elif self.state == "click_react":
            elapsed = time.time() - self.state_entered_at
            raise_amt = int(11 * math.sin(min(elapsed, 0.5) * math.pi / 0.5))
            self._draw_arm(painter, ox - 4,  oy + 25 - raise_amt, -1, 15, outfit_color, colors, scale)
            self._draw_arm(painter, ox + 21, oy + 25 - raise_amt,  1, 15, outfit_color, colors, scale)
        elif self.state == "walk":
            arm_offset = 3 if self.frame % 2 else -3
            self._draw_arm(painter, ox - 4,  oy + 23 + arm_offset, -1, 15, outfit_color, colors, scale)
            self._draw_arm(painter, ox + 21, oy + 23 - arm_offset,  1, 15, outfit_color, colors, scale)
        elif self.state == "run":
            # Exaggerated fast pumping arms
            arm_offset = 7 if self.frame % 2 else -7
            self._draw_arm(painter, ox - 5,  oy + 20 + arm_offset, -1, 16, outfit_color, colors, scale)
            self._draw_arm(painter, ox + 21, oy + 20 - arm_offset,  1, 16, outfit_color, colors, scale)
        elif self.state == "playful":
            # Both arms raised in celebration, slight wave
            wave = int(3 * math.sin(time.time() * 8))
            self._draw_arm(painter, ox - 4,  oy + 16 + wave, -1, 14, outfit_color, colors, scale)
            self._draw_arm(painter, ox + 21, oy + 16 - wave,  1, 14, outfit_color, colors, scale)
        else:
            # idle / sit / coding / peek — arms resting at sides, with a
            # subtle idle sway so they don't look frozen/pasted-on.
            sway = 1 if self.frame % 4 in (1, 2) else 0
            self._draw_arm(painter, ox - 4,  oy + 24 + sway, -1, 15, outfit_color, colors, scale)
            self._draw_arm(painter, ox + 21, oy + 24 + sway,  1, 15, outfit_color, colors, scale)

        # Eyes
        eye_y = oy + 15
        if self.state == "peek":
            self._rect(painter, ox + 7,  eye_y - 1, 4, 4, colors["ink"], scale)
            self._rect(painter, ox + 15, eye_y - 1, 4, 4, colors["ink"], scale)
            # Shine dots on peek eyes
            self._rect(painter, ox + 8,  eye_y - 1, 1, 1, "#ffffff", scale)
            self._rect(painter, ox + 16, eye_y - 1, 1, 1, "#ffffff", scale)
        elif self.system.battery_low:
            # Tired/droopy eyes — thin horizontal slits
            self._rect(painter, ox + 7,  eye_y + 1, 4, 1, colors["ink"], scale)
            self._rect(painter, ox + 15, eye_y + 1, 4, 1, colors["ink"], scale)
        elif self.state in ("playful", "click_react"):
            # Big sparkly eyes for playful/excited state
            self._rect(painter, ox + 7,  eye_y - 1, 4, 4, colors["ink"], scale)
            self._rect(painter, ox + 15, eye_y - 1, 4, 4, colors["ink"], scale)
            self._rect(painter, ox + 8,  eye_y - 1, 1, 1, "#ffffff", scale)
            self._rect(painter, ox + 16, eye_y - 1, 1, 1, "#ffffff", scale)
        else:
            self._rect(painter, ox + 8,  eye_y, 2, 3, colors["ink"], scale)
            self._rect(painter, ox + 16, eye_y, 2, 3, colors["ink"], scale)
            # Shine dot — small white pixel at top-left of each eye
            self._rect(painter, ox + 8,  eye_y, 1, 1, "#ffffff", scale)
            self._rect(painter, ox + 16, eye_y, 1, 1, "#ffffff", scale)

        if self.traits.get("glasses"):
            self._rect(painter, ox + 6,  eye_y - 1, 6, 4, colors["ink"], scale)
            self._rect(painter, ox + 14, eye_y - 1, 6, 4, colors["ink"], scale)
            self._rect(painter, ox + 12, eye_y,     2, 1, colors["ink"], scale)

        # Blush cheeks — tiny pink squares under the eyes, always visible
        # for a cute/friendly look; skipped when asleep (handled in draw_sleeping)
        blush_alpha = 180
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        blush_col = QColor(255, 160, 160, blush_alpha)
        painter.fillRect((ox + 6) * scale, (eye_y + 3) * scale, 2 * scale, scale, blush_col)
        painter.fillRect((ox + 17) * scale, (eye_y + 3) * scale, 2 * scale, scale, blush_col)

        # Mouth — small smile below eyes
        mouth_y = eye_y + 6
        if self.state in ("music", "playful", "click_react"):
            # Big open smile
            self._rect(painter, ox + 8,  mouth_y,     5, 1, colors["ink"], scale)
            self._rect(painter, ox + 7,  mouth_y - 1, 1, 1, colors["ink"], scale)
            self._rect(painter, ox + 13, mouth_y - 1, 1, 1, colors["ink"], scale)
        elif self.state == "coding":
            # Focused neutral line
            self._rect(painter, ox + 9, mouth_y, 3, 1, colors["ink"], scale)
        else:
            # Default small smile
            self._rect(painter, ox + 9,  mouth_y,     3, 1, colors["ink"], scale)
            self._rect(painter, ox + 8,  mouth_y - 1, 1, 1, colors["ink"], scale)
            self._rect(painter, ox + 12, mouth_y - 1, 1, 1, colors["ink"], scale)

        # CPU-stressed sweat drop — small blue teardrop at the temple,
        # animated with a gentle bob so it doesn't look static. Shown
        # instead of (not alongside) the battery-low expression so the two
        # don't visually compete for the same small amount of face space.
        if self.system.cpu_high and not self.system.battery_low and self.state != "sleep":
            drop_bob = 1 if self.frame % 4 in (2, 3) else 0
            drop_x   = ox + 18
            drop_y   = eye_y + 2 + drop_bob
            self._rect(painter, drop_x, drop_y,     2, 3, "#54a7ff", scale)
            self._rect(painter, drop_x - 1, drop_y + 3, 4, 1, "#54a7ff", scale)

        # Legs
        if self.state == "run":
            # Big exaggerated running stride
            leg_offset = 5 if self.frame % 2 else -5
        elif self.state == "playful":
            # Hopping — both legs slightly bent together
            leg_offset = 2 if self.frame % 4 in (0, 1) else 0
        elif self.state in ("walk", "music"):
            leg_offset = 2 if self.frame % 2 else 0
        else:
            leg_offset = 0
        # Leg shading — slightly darker inner strip for depth
        self._rect(painter, ox + 5,  oy + 42, 6, 10 + leg_offset, colors["pants"], scale)
        self._rect(painter, ox + 15, oy + 42, 6, 10 - leg_offset, colors["pants"], scale)
        # Pant shading strip
        self._rect(painter, ox + 9,  oy + 42, 1, 10 + leg_offset, colors["pants_shade"], scale)
        self._rect(painter, ox + 19, oy + 42, 1, 10 - leg_offset, colors["pants_shade"], scale)
        # Shoes — small dark blocks at foot
        self._rect(painter, ox + 4,  oy + 50 + leg_offset, 8, 3, colors["ink"], scale)
        self._rect(painter, ox + 14, oy + 50 - leg_offset, 8, 3, colors["ink"], scale)

        # ── Text overlays ─────────────────────────────────────────────────────
        painter.setPen(QColor(colors["ink"]))
        font = painter.font()
        font.setBold(True)

        # Speech bubble — shared between click reactions and random idle
        # one-liners, which differ only in: whether an emoji accompanies
        # the text, and which condition keeps the bubble visible.
        show_click_bubble = (self.state == "click_react"
                              and (time.time() - self.state_entered_at) < STATE_DURATIONS["click_react"] / 1000)
        show_idle_bubble  = self._idle_speech_active and self.state != "click_react"

        if show_click_bubble or show_idle_bubble:
            font.setPointSize(8)
            painter.setFont(font)
            fm = painter.fontMetrics()
            # Width hugs the text (with padding) so longer idle lines like
            # "*stares at cursor*" aren't clipped by a bubble sized for
            # short click-reaction words like "hi!".
            text_w   = fm.horizontalAdvance(self.speech_text)
            bubble_w = min(max(text_w + 16, 50), 140)
            bubble_h = 22
            bubble_x = (ox + 2) * scale
            bubble_y = (oy - 20) * scale

            painter.fillRect(bubble_x, bubble_y, bubble_w, bubble_h, QColor("#ffffff"))
            painter.setPen(QColor(colors["ink"]))
            painter.drawRect(bubble_x, bubble_y, bubble_w, bubble_h)
            painter.drawText(bubble_x + 6, bubble_y + 15, self.speech_text)

            if self.reaction_emoji:
                font.setPointSize(13)
                painter.setFont(font)
                painter.drawText((ox + 24) * scale, (oy - 4) * scale, self.reaction_emoji)

        # Run speed lines — horizontal streaks behind the companion
        if self.state == "run":
            painter.setPen(QPen(QColor(colors["ink"]), 1))
            streak_x_base = (ox - 8 if self.direction > 0 else ox + 25) * scale
            for i, (sy, sw) in enumerate([(oy + 20, 10), (oy + 28, 7), (oy + 35, 5)]):
                alpha = 180 - i * 40
                streak_col = QColor(colors["ink"])
                streak_col.setAlpha(alpha)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(streak_col)
                painter.fillRect(
                    int(streak_x_base - (10 * scale if self.direction < 0 else 0)),
                    sy * scale, sw * scale, scale, streak_col
                )

        # Playful sparkles floating around
        if self.state == "playful":
            sparkle_colors = ["#f59e0b", "#ec4899", "#6366f1", "#10b981"]
            t = time.time()
            for i, (dx, dy) in enumerate([(-12, -18), (16, -10), (18, -24), (-8, -28)]):
                phase = t * 3 + i * 1.5
                sx = int((ox + dx + math.sin(phase) * 4) * scale)
                sy = int((oy + dy + math.cos(phase) * 3) * scale)
                col = QColor(sparkle_colors[i % len(sparkle_colors)])
                painter.fillRect(sx, sy, 2 * scale, 2 * scale, col)
                painter.fillRect(sx - scale, sy + scale, scale, scale, col)
                painter.fillRect(sx + 2 * scale, sy + scale, scale, scale, col)
                painter.fillRect(sx, sy + 2 * scale, 2 * scale, scale, col)

        # Music notes
        if self.state == "music":
            note_y = int(math.sin(time.time() * 4) * 3) + oy - 6
            font.setPointSize(9)
            painter.setFont(font)
            painter.setPen(QColor(colors["ink"]))
            painter.drawText((ox + 22) * scale, note_y * scale,       "♪")
            painter.drawText((ox + 27) * scale, (note_y + 5) * scale, "♫")

        # Low-battery badge — small icon pinned to a corner of the widget
        # (not anchored to the sprite, so it stays put and readable
        # regardless of which state/animation is playing).
        if self.system.battery_low:
            self._draw_battery_badge(painter, colors)

        # ── Focus ring ────────────────────────────────────────────────────────
        if getattr(self, "_focus_mode", False) and getattr(self, "_pomo_active", False):
            phase, progress = self._pomo_progress()
            cx_f   = WIDGET_W / 2
            cy_f   = WIDGET_H / 2
            radius = WIDGET_W / 2 - 4
            ring_col = QColor("#0ea5e9") if phase == "work" else QColor("#22c55e")
            bg_pen = QPen(QColor(80, 80, 80, 55), 4)
            painter.setPen(bg_pen)
            painter.drawEllipse(QPointF(cx_f, cy_f), radius, radius)
            arc_pen = QPen(ring_col, 4)
            arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(arc_pen)
            span = int(-progress * 360 * 16)
            painter.drawArc(int(cx_f - radius), int(cy_f - radius),
                            int(radius * 2), int(radius * 2), 90 * 16, span)
            painter.setPen(QColor(colors["ink"]))
            fr = painter.font(); fr.setPointSize(6); fr.setBold(True)
            painter.setFont(fr)
            painter.drawText(int(cx_f) - 14, WIDGET_H - 6, self._pomo_remaining_str())
            fr.setPointSize(4); painter.setFont(fr)
            painter.drawText(int(cx_f) - 9, 10,
                             "WORK" if phase == "work" else "BREAK")

        # ── Todo sign ─────────────────────────────────────────────────────────
        if getattr(self, "_todo_active", False) and self._todo_text:
            ft = painter.font(); ft.setPointSize(5); ft.setBold(True)
            painter.setFont(ft)
            txt = self._todo_text[:20]
            tw  = len(txt) * 4 + 6
            tx  = (WIDGET_W - tw) // 2
            painter.fillRect(tx, 2, tw, 12, QColor("#f8c14a"))
            painter.setPen(QColor(colors["ink"]))
            painter.drawRect(tx, 2, tw, 12)
            painter.drawText(tx + 3, 11, txt)

        # Radial wheel renders on top of everything
        if self.wheel_open:
            self._draw_wheel(painter, colors)

    def _draw_battery_badge(self, painter: QPainter, colors: dict):
        """Small low-battery icon (outline + a short red fill bar) pinned
        to the top-left corner of the widget, with a slow pulse so it
        catches the eye without being distracting."""
        x, y = 6, 6
        w, h = 16, 9
        pulse = 0.55 + 0.45 * abs(math.sin(time.time() * 2))

        painter.setPen(QPen(QColor(colors["ink"]), 2))
        painter.setBrush(QColor(255, 255, 255, 230))
        painter.drawRect(x, y, w, h)
        # Battery "nub" on the right end
        painter.drawRect(x + w, y + 2, 2, h - 4)

        fill_color = QColor("#ff6b6b")
        fill_color.setAlphaF(pulse)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill_color)
        painter.drawRect(x + 2, y + 2, 4, h - 4)

    def _draw_wheel(self, painter: QPainter, colors: dict):
        """Right-click radial menu: Sleep / Vibe / Walk, drawn as vibrant
        emoji-style circular bubbles arranged around the sprite."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        cx, cy = self.wheel_center.x(), self.wheel_center.y()
        n = len(self.wheel_options)

        # Dim backdrop circle behind the whole wheel for contrast
        backdrop_r = WHEEL_RADIUS + WHEEL_ITEM_RADIUS + 6
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(18, 21, 31, 60))
        painter.drawEllipse(QPointF(cx, cy), backdrop_r, backdrop_r)

        # Vibrant, distinct color per wheel option
        WHEEL_COLORS = {
            "sleep":   ("#6366f1", "#818cf8", "#e0e7ff"),  # indigo
            "music":   ("#f97316", "#fb923c", "#fed7aa"),  # orange
            "walk":    ("#10b981", "#34d399", "#d1fae5"),  # emerald
            "playful": ("#ec4899", "#f472b6", "#fce7f3"),  # pink
            "run":     ("#ef4444", "#f87171", "#fee2e2"),  # red
            "focus":   ("#0ea5e9", "#38bdf8", "#e0f2fe"),  # cyan
        }

        for i, option in enumerate(self.wheel_options):
            angle = (2 * math.pi / n) * i - math.pi / 2
            item_x = cx + WHEEL_RADIUS * math.cos(angle)
            item_y = cy + WHEEL_RADIUS * math.sin(angle)

            is_hover = (self.wheel_hover == i)
            is_active = (option["id"] == self.manual_override)

            base_color, hover_color, active_color = WHEEL_COLORS.get(
                option["id"], ("#64748b", "#94a3b8", "#e2e8f0"))

            if is_hover:
                fill_color = hover_color
                outline_width = 3
            elif is_active:
                fill_color = active_color
                outline_width = 3
            else:
                fill_color = base_color
                outline_width = 2

            # Draw shadow for depth
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 0, 0, 30))
            painter.drawEllipse(QPointF(item_x + 2, item_y + 2), WHEEL_ITEM_RADIUS + 1, WHEEL_ITEM_RADIUS + 1)

            # Draw main circle with gradient for emoji effect
            gradient = QRadialGradient(QPointF(item_x - 3, item_y - 3), WHEEL_ITEM_RADIUS)
            gradient.setColorAt(0, QColor(fill_color).lighter(120))
            gradient.setColorAt(1, QColor(fill_color).darker(110))

            painter.setPen(QPen(QColor(colors["ink"]), outline_width))
            painter.setBrush(gradient)
            painter.drawEllipse(QPointF(item_x, item_y), WHEEL_ITEM_RADIUS, WHEEL_ITEM_RADIUS)

            # A thin "active" ring outside the bubble so the currently-locked
            # state is unmistakable even at a glance.
            if is_active:
                painter.setPen(QPen(QColor(fill_color).darker(140), 2))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawEllipse(QPointF(item_x, item_y), WHEEL_ITEM_RADIUS + 4, WHEEL_ITEM_RADIUS + 4)

            # Emoji icon centered in bubble (font-metric based centering so
            # it stays visually centered regardless of glyph width)
            font = painter.font()
            font.setPointSize(18)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor(colors["ink"]))
            fm = painter.fontMetrics()
            emoji_rect = fm.boundingRect(option["emoji"])
            painter.drawText(
                int(item_x - emoji_rect.width() / 2),
                int(item_y + emoji_rect.height() / 2.6),
                option["emoji"]
            )

            # Label below the bubble — small rounded background chip behind
            # the text so it stays legible over any wallpaper/window colors.
            font.setPointSize(8)
            font.setBold(True)
            painter.setFont(font)
            fm = painter.fontMetrics()
            label_w = fm.horizontalAdvance(option["label"])
            label_y = item_y + WHEEL_ITEM_RADIUS + 16

            chip_pad_x, chip_pad_y = 5, 3
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 215))
            painter.drawRoundedRect(
                int(item_x - label_w / 2 - chip_pad_x), int(label_y - fm.ascent() - chip_pad_y),
                int(label_w + chip_pad_x * 2), int(fm.height() + chip_pad_y * 2),
                4, 4
            )
            painter.setPen(QColor(colors["ink"]))
            painter.drawText(int(item_x - label_w / 2), int(label_y), option["label"])

        # Center hub — emoji-style happy face with vibrant color
        painter.setPen(Qt.PenStyle.NoPen)
        
        # Center circle background with gradient
        center_gradient = QRadialGradient(QPointF(cx - 2, cy - 2), WHEEL_CENTER_GAP)
        center_gradient.setColorAt(0, QColor("#fbbf24").lighter(130))
        center_gradient.setColorAt(1, QColor("#f59e0b").darker(120))
        painter.setBrush(center_gradient)
        painter.drawEllipse(QPointF(cx, cy), WHEEL_CENTER_GAP, WHEEL_CENTER_GAP)
        
        # Center circle outline
        painter.setPen(QPen(QColor(colors["ink"]), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), WHEEL_CENTER_GAP, WHEEL_CENTER_GAP)
        
        # Add a small happy face to the center hub
        face_scale = WHEEL_CENTER_GAP - 2
        painter.setPen(QColor(colors["ink"]))
        # Left eye
        painter.drawPoint(int(cx - face_scale / 3), int(cy - face_scale / 4))
        # Right eye  
        painter.drawPoint(int(cx + face_scale / 3), int(cy - face_scale / 4))
        # Small smile
        painter.drawArc(int(cx - face_scale / 2), int(cy - face_scale / 6), int(face_scale), int(face_scale / 2), 0, 180 * 16)

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

    def _draw_sleep_peek(self, painter: QPainter, colors: dict, scale: int):
        """Draw just the companion's head peeking up from the bottom edge.
        Only the top portion of the widget is visible (we positioned widget
        so only the head shows above the screen bottom)."""
        p  = painter
        S  = scale
        ox = (WIDGET_W // S) // 2 - 12   # same horizontal centre as normal sprite

        def px(x, y, w, h, col):
            from PyQt6.QtGui import QColor
            p.fillRect(int(x * S), int(y * S), int(w * S), int(h * S),
                       QColor(col) if isinstance(col, str) else col)

        # Head — positioned near widget TOP so it shows above screen floor
        head_y = 2
        px(ox,      head_y,     24, 22, colors["skin"])        # head
        px(ox,      head_y,     24,  5, colors["hair"])        # hair
        px(ox + 2,  head_y + 5, 20,  3, colors["hair"])        # hair fringe

        # Wide peeking eyes — big + alert
        px(ox + 5,  head_y + 9,  5, 5, colors["ink"])
        px(ox + 14, head_y + 9,  5, 5, colors["ink"])
        px(ox + 6,  head_y + 9,  2, 2, "#ffffff")              # shine L
        px(ox + 15, head_y + 9,  2, 2, "#ffffff")              # shine R

        # Glasses if trait set
        if self.traits.get("glasses"):
            px(ox + 4,  head_y + 8,  7, 7, colors["ink"])
            px(ox + 13, head_y + 8,  7, 7, colors["ink"])
            px(ox + 11, head_y + 10, 2, 1, colors["ink"])

        # Hands gripping the edge
        hand_y = head_y + 20
        px(ox + 2,  hand_y, 6, 4, colors["skin"])
        px(ox + 16, hand_y, 6, 4, colors["skin"])
        px(ox + 2,  hand_y, 6, 1, colors["skin_shade"])
        px(ox + 16, hand_y, 6, 1, colors["skin_shade"])

        # Sweat drop — "caught!" expression
        px(ox + 27, head_y + 5, 2, 4, "#54a7ff")
        px(ox + 26, head_y + 9, 4, 2, "#54a7ff")

        # Annoyed X eyes after combo wake
        if getattr(self, "_annoyed", False) and time.time() < self._annoyed_until:
            painter.setPen(QColor(colors["ink"]))
            f2 = p.font(); f2.setBold(True); f2.setPointSize(5)
            p.setFont(f2)
            p.drawText(int((ox + 5) * S), int((head_y + 15) * S), "X")
            p.drawText(int((ox + 14) * S), int((head_y + 15) * S), "X")

        # Nightcap at 2–4 AM or deep sleep
        import datetime
        hr = datetime.datetime.now().hour
        if getattr(self, "_deep_sleep", False) or (2 <= hr < 4):
            px(ox + 6,  head_y - 5,  12, 2, "#6b21a8")
            px(ox + 8,  head_y - 9,   8, 4, "#6b21a8")
            px(ox + 10, head_y - 12,  4, 3, "#6b21a8")
            px(ox + 11, head_y - 14,  2, 2, "#f8c14a")   # star tip
            # Purple tint
            p.fillRect(0, 0, WIDGET_W, WIDGET_H, QColor(80, 0, 120, 50))

        # Sleep talk bubble
        if getattr(self, "_sleep_talk_show", False) and self._sleep_talk_text:
            txt = self._sleep_talk_text
            tw  = min(len(txt) * 5 + 6, WIDGET_W - 4)
            p.fillRect(2, 0, tw, 13, QColor("#ffffff"))
            p.setPen(QColor(colors["ink"]))
            p.drawRect(2, 0, tw, 13)
            f3 = p.font(); f3.setPointSize(4); f3.setBold(True); p.setFont(f3)
            p.drawText(4, 10, txt[:20])

    def _draw_sleeping(self, painter: QPainter, colors: dict, scale: int):

        """
        Companion floats in the air in sleep position — no bed.
        Body tilted horizontally, eyes closed, Zzz bubbles floating up.
        """
        import math
        p = painter
        S = scale

        def px(x, y, w, h, col):
            c = QColor(col) if isinstance(col, str) else col
            p.fillRect(int(x * S), int(y * S), int(w * S), int(h * S), c)

        drift  = math.sin(self.sleep_phase * 0.8) * 2   # gentle float up/down
        zzz_rise = int(math.sin(self.sleep_phase * 0.5) * 4)

        # Canvas centre
        W = WIDGET_W // S
        H = WIDGET_H // S
        CX = W // 2   # horizontal centre
        CY = H // 2 + int(drift)  # vertical centre, gently floating

        # ── Body (lying horizontal, head to the left) ──────────────────────
        # Head
        px(CX - 18, CY - 6, 12, 12, colors["skin"])       # head block
        px(CX - 16, CY - 4,  8,  2, colors["skin_shade"]) # face shading

        # Closed eyes (two small dashes)
        px(CX - 16, CY - 2,  3,  1, colors["ink"])
        px(CX - 11, CY - 2,  3,  1, colors["ink"])

        # Hair on top of head
        px(CX - 18, CY - 6, 12,  3, colors["hair"])

        # Body (horizontal rectangle)
        px(CX - 6,  CY - 4, 20,  8, colors["outfit"])     # torso
        px(CX - 6,  CY - 4,  3,  8, colors["outfit"])     # left shoulder join

        # Legs stretched out to the right
        px(CX + 14, CY - 3,  8,  4, colors["outfit"])     # upper legs
        px(CX + 20, CY - 2,  6,  3, colors["skin"])       # feet

        # Arms tucked under head / along body
        px(CX - 4,  CY + 3, 14,  3, colors["skin"])       # arm along body

        # ── Zzz floating above ─────────────────────────────────────────────
        font = p.font()
        font.setBold(True)
        font.setPointSize(max(5, 7 * S // 2))
        p.setFont(font)
        p.setPen(QColor(colors["ink"]))
        zx = int((CX + 6) * S)
        zy = int((CY - 14) * S) - zzz_rise
        p.drawText(zx,          zy,          "z")
        p.drawText(zx + 5 * S,  zy - 4 * S, "Z")
        p.drawText(zx + 11 * S, zy - 9 * S, "Z")

    def _rect(self, painter, x, y, w, h, color, scale):
        painter.fillRect(x * scale, y * scale, w * scale, h * scale, QColor(color))

    def _draw_arm(self, painter, x, y, side, length, sleeve_color, colors, scale):
        """Draw one arm as a short outfit-colored sleeve with a clearly
        visible rounded hand at the end. `side` is -1 for the left arm
        (sleeve sits at x, hand below) or +1 for the right arm — both arms
        share the same draw order so they read identically.
        x, y = unscaled top-left of the sleeve. length = total arm length."""
        arm_w     = 5
        sleeve_h  = max(5, int(length * 0.45))
        hand_h    = length - sleeve_h
        hand_w    = arm_w + 1   # hand reads slightly wider than the sleeve

        # Sleeve (upper arm, matches outfit so it doesn't look like a
        # separate stick limb)
        self._rect(painter, x, y, arm_w, sleeve_h, sleeve_color, scale)

        # Hand (lower arm + hand as one rounded blob, skin-toned)
        hand_x = x - (hand_w - arm_w) // 2
        hand_y = y + sleeve_h
        self._rect(painter, hand_x, hand_y, hand_w, hand_h, colors["skin"], scale)

        # Small shading nub at the hand's outer corner to suggest a knuckle/
        # rounded fist silhouette instead of a flat block.
        shade_x = hand_x + (hand_w - 2 if side > 0 else 0)
        self._rect(painter, shade_x, hand_y + hand_h - 3, 2, 3, colors["skin_shade"], scale)

        # Thin outline along the bottom of the hand for definition against
        # similarly-colored backgrounds.
        self._rect(painter, hand_x, hand_y + hand_h - 1, hand_w, 1, colors["ink"], scale)

    def _colors(self):
        palette = self.traits.get("palette") or ["#1f2937", "#f59e0b", "#22c55e", "#f8fafc"]

        # Priority: outfitColor (explicit) > palette[2] (from backend) > default green
        # This ensures custom outfit colors always apply, even on old configs
        outfit_color = self.traits.get("outfitColor")
        if not outfit_color and len(palette) > 2:
            outfit_color = palette[2]
        if not outfit_color:
            outfit_color = "#22c55e"
        

        hair_col = QColor(palette[0])
        return {
            "hair":         palette[0],
            "hair_hi":      QColor(hair_col).lighter(160).name(),
            "skin":         "#f5c8a8",
            "skin_shade":   "#e0a87a",
            "skin_hi":      "#fde3c8",
            "outfit":       outfit_color,
            "pants":        "#334155",
            "pants_shade":  "#1e293b",
            "ink":          "#0f172a",
            "hat":          palette[1] if len(palette) > 1 else "#f59e0b",
            "hat_accent":   palette[0],
            "cape":         palette[0],
        }


# ─── Entry point ──────────────────────────────────────────────────────────────
def _app_root() -> Path:
    """Directory PixelMate should look in for config.json and write any
    local files. When running as a plain .py script this is the script's
    own folder. When PyInstaller has frozen this into a .exe (--onefile),
    sys.argv[0] points into a temporary extraction folder instead of next
    to the actual .exe, so we use sys.executable's location there instead
    — that's what makes "drop a config.json next to PixelMate.exe" work
    after installation."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(sys.argv[0]).resolve().parent


def load_config() -> dict:
    root        = _app_root()
    config_path = root / "config.json"
    if not config_path.exists():
        config_path = Path.cwd() / "config.json"
    if config_path.exists():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
    else:
        cfg = {"name": "PixelMate", "traits": {}, "behavior": {}}

    # ── Patch old configs saved before the behavior/palette fix ───────────────
    # Ensure behavior dict has all expected keys so companion code never
    # KeyErrors on a missing entry from an old download.
    _BEHAVIOR_DEFAULTS = {
        "hat": "none", "scarf": False, "cape": False, "badge": False,
        "clickReaction": True, "reactionTemplate": "expressive",
        "idleSleep": True, "idlePeek": True, "idleSpeech": True,
        "musicVibe": True, "vibeDance": True, "hasPet": True,
    }
    existing_behavior = cfg.get("behavior") or {}
    cfg["behavior"] = {**_BEHAVIOR_DEFAULTS, **existing_behavior}

    # If traits carries an explicit outfitColor (written by new generator),
    # make sure palette[2] matches it — this fixes old downloads where
    # palette[2] was the default green #22c55e.
    traits = cfg.get("traits", {})
    explicit = traits.get("outfitColor")
    palette  = list(traits.get("palette") or [])
    if explicit and len(palette) > 2 and palette[2] != explicit:
        # outfitColor exists but palette[2] is stale — sync palette to match
        palette[2] = explicit
        traits["palette"] = palette
        cfg["traits"] = traits
    elif not explicit and len(palette) > 2 and palette[2] != "#22c55e":
        # outfitColor missing but palette[2] has a custom color — backfill it
        traits["outfitColor"] = palette[2]
        cfg["traits"] = traits

    return cfg


def _build_tray_icon() -> QIcon:
    """Draw a small pixel-art icon for the system tray entirely in code, so
    the app doesn't depend on a separate .ico asset file shipping alongside
    it. A simple 16x16 face on a rounded mint-green square, scaled up for
    crisp rendering on high-DPI taskbars."""
    size = 64
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor("#0f172a"), 4))
    painter.setBrush(QColor("#38d996"))
    painter.drawRoundedRect(4, 4, size - 8, size - 8, 14, 14)

    # Simple face: two eyes + a smile, echoing the desktop sprite's look.
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#0f172a"))
    painter.drawRect(18, 26, 8, 8)
    painter.drawRect(38, 26, 8, 8)

    painter.setPen(QPen(QColor("#0f172a"), 4, cap=Qt.PenCapStyle.RoundCap))
    painter.drawArc(16, 30, 32, 20, 200 * 16, 140 * 16)
    painter.end()

    return QIcon(pixmap)


def _setup_tray_icon(app: QApplication, companion: "PixelCompanion") -> QSystemTrayIcon:
    """Adds a system tray (notification area) icon with a right-click menu
    for showing/hiding the companion and quitting the app — this is the
    only way to close PixelMate, since the companion window itself has no
    title bar or close button by design."""
    tray = QSystemTrayIcon(_build_tray_icon(), app)
    tray.setToolTip("PixelMate — right-click for options")

    menu = QMenu()

    toggle_action = QAction("Hide PixelMate", menu)

    def toggle_visibility():
        # companion.hide() is called internally during sleep animation —
        # use a dedicated flag so tray toggle always works correctly
        if getattr(companion, '_tray_hidden', False):
            companion._tray_hidden = False
            # wake companion up if sleeping
            if companion.state == "sleep":
                companion.sleep_anim_phase = "rising"
            companion.show()
            toggle_action.setText("Hide PixelMate")
        else:
            companion._tray_hidden = True
            # abort any sleep animation and just hide
            companion.sleep_anim_phase = None
            companion.hide()
            toggle_action.setText("Show PixelMate")

    toggle_action.triggered.connect(toggle_visibility)
    menu.addAction(toggle_action)

    menu.addSeparator()

    # ── Productivity submenu ───────────────────────────────────────────────
    prod_menu = menu.addMenu("⏱ Productivity")

    pomo_action = QAction("▶ Start Pomodoro (25/5)", menu)
    def toggle_pomo():
        if companion._focus_mode:
            companion._stop_focus_mode()
            pomo_action.setText("▶ Start Pomodoro (25/5)")
        else:
            companion._start_focus_mode()
            pomo_action.setText("⏹ Stop Pomodoro")
    pomo_action.triggered.connect(toggle_pomo)
    prod_menu.addAction(pomo_action)

    def set_custom_pomo():
        from PyQt6.QtWidgets import QInputDialog
        mins, ok = QInputDialog.getInt(None, "Pomodoro", "Work minutes:", 25, 1, 120)
        if ok:
            companion._pomo_work_mins = mins
            companion._start_focus_mode()
            pomo_action.setText("⏹ Stop Pomodoro")
    prod_menu.addAction(QAction("Custom Pomodoro...", menu,
                                triggered=lambda: set_custom_pomo()))

    prod_menu.addSeparator()

    def set_todo_fn():
        from PyQt6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(None, "Task Sign", "Current task (20 chars):")
        if ok:
            companion.set_todo(text)
    prod_menu.addAction(QAction("📝 Set Task Sign...", menu,
                                triggered=lambda: set_todo_fn()))
    prod_menu.addAction(QAction("✖ Clear Task Sign", menu,
                                triggered=lambda: companion.set_todo("")))

    menu.addSeparator()
    quit_action = QAction("Quit PixelMate", menu)
    quit_action.triggered.connect(app.quit)
    menu.addAction(quit_action)

    tray.setContextMenu(menu)

    # Left-click (or double-click) the tray icon to quickly show/hide too —
    # most tray apps support this in addition to the right-click menu.
    def on_activated(reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            toggle_visibility()

    tray.activated.connect(on_activated)
    tray.show()
    return tray


class PixelDog(QWidget):
    """
    A tiny pixel-art Golden Retriever that follows the companion around.
    It mirrors the companion's state (walk/run/sleep/idle/playful/music)
    and always stays a fixed offset to its left or right depending on
    direction.  Drawn entirely in code — no assets needed.
    """

    # Offset from the companion's position (px)
    FOLLOW_DIST = 8    # horizontal gap (tight, right next to companion)
    FOLLOW_Y    = 10   # dog sits slightly lower than companion (feet level)

    def __init__(self, companion: "PixelCompanion"):
        super().__init__()
        self.companion = companion
        self.frame     = 0
        self._timer    = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(80)

        # Window flags: same as companion — frameless, always-on-top, transparent
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(48, 48)
        self._place()

    # ── Positioning ───────────────────────────────────────────────────────────

    def _place(self):
        """Snap the dog to the correct position relative to the companion."""
        c   = self.companion
        cx  = c.x()
        cy  = c.y() + c.height() - self.height() + self.FOLLOW_Y

        if c.direction >= 0:
            # companion faces right → dog to the left
            dx = cx - self.FOLLOW_DIST - self.width()
        else:
            # companion faces left → dog to the right
            dx = cx + c.width() + self.FOLLOW_DIST

        # Clamp to screen
        sr  = c._screen_geometry()
        dx  = max(sr.left(), min(dx, sr.right() - self.width()))
        dy  = max(sr.top(),  min(cy, sr.bottom() - self.height()))
        self.move(int(dx), int(dy))

    # ── Animation tick ────────────────────────────────────────────────────────

    def _tick(self):
        self.frame = (self.frame + 1) % 16
        self._place()
        self.update()

    # ── Drawing ───────────────────────────────────────────────────────────────

    def paintEvent(self, _event):                        # noqa: N802
        import math, random
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        c     = self.companion
        is_sleeping = (c.state == "sleep" and c.sleep_anim_phase == "hidden")
        state = c.state
        frame = self.frame
        flip  = c.direction < 0

        # Dog curled up while companion is hidden
        if is_sleeping:
            def dp(x, y, w, h, col):
                painter.fillRect(x, y, w, h, QColor(col) if isinstance(col, str) else col)
            dp(6,  28, 34, 12, "#d4922a")
            dp(8,  24, 14,  8, "#d4922a")
            dp(10, 26,  8,  4, "#f0c060")
            dp(8,  24, 14,  3, "#8b5a10")
            dp(12, 28,  4,  2, "#2a1a0a")
            dp(30, 30, 10,  6, "#d4922a")
            dp(36, 26,  6,  4, "#d4922a")
            bob = int(math.sin(frame * 0.4))
            dp(34, 12 + bob, 5, 5, "#f6f7ef")
            painter.setPen(QColor("#12151f"))
            fz = painter.font(); fz.setPointSize(4); fz.setBold(True)
            painter.setFont(fz)
            painter.drawText(34, 20 + bob, "z")
            # Bone dream bubble
            if (frame // 8) % 2 == 0:
                dp(16, 5, 14, 5, "#f6f7ef")
                dp(14, 3,  4, 4, "#f6f7ef")
                dp(28, 3,  4, 4, "#f6f7ef")
            painter.end()
            return

        def px(x, y, w, h, col):
            if flip:
                x = 48 - x - w
            painter.fillRect(int(x), int(y), int(w), int(h),
                             QColor(col) if isinstance(col, str) else col)

        # ── Golden Retriever palette ───────────────────────────────────────────
        GOLD  = "#d4922a"   # main coat
        LIGHT = "#f0c060"   # chest / muzzle / paw lighter fur
        DARK  = "#8b5a10"   # shading / ears
        NOSE  = "#2a1a0a"   # nose + eyes
        TONGUE= "#e05060"   # tongue (panting)
        WHITE = "#f8f0dc"   # paw tips

        # ── Body layout (48×48 canvas, dog occupies bottom ~32px) ─────────────
        # Body Y base
        BY = 16
        # Leg animation
        leg_swing = frame % 4 in (1, 2) and state in ("walk", "run", "playful", "music")

        if state == "sleep":
            # Dog curled up sleeping — oval body + head tucked
            px(8,  28, 28, 12, GOLD)    # body oval
            px(10, 26, 24,  4, LIGHT)   # back highlight
            px(8,  36, 10,  4, DARK)    # tail curl
            px(32, 28, 8,   8, GOLD)    # head tucked in
            px(34, 30, 4,   4, LIGHT)   # muzzle
            px(34, 30, 2,   2, NOSE)    # eye closed
            px(36, 33, 3,   2, NOSE)    # nose
            # Zzz tiny
            font = painter.font(); font.setBold(True); font.setPointSize(6)
            painter.setFont(font)
            painter.setPen(QColor(NOSE))
            painter.drawText(36, 22, "z")
        else:
            # Standing / walking dog (side view)

            # Tail — wag when happy (idle/playful/music)
            wag = int(math.sin(frame / 2 * math.pi) * 4) if state in ("idle", "playful", "music") else 0
            px(4,  BY - 4 + wag, 6, 4, GOLD)    # tail up
            px(4,  BY + wag,     4, 4, GOLD)

            # Body
            px(10, BY + 2,  26, 14, GOLD)
            px(10, BY + 2,  26,  4, LIGHT)   # back lighter stripe
            px(10, BY + 12, 26,  4, DARK)    # belly shadow

            # Legs
            loff = 3 if leg_swing else 0
            px(12, BY + 14,  5, 10 + loff,   GOLD)   # front-left leg
            px(18, BY + 14,  5, 10 - loff,   GOLD)   # front-right leg
            px(28, BY + 14,  5, 10 - loff,   GOLD)   # back-left leg
            px(34, BY + 14,  5, 10 + loff,   GOLD)   # back-right leg
            # Paw tips
            for lx in [12, 18, 28, 34]:
                px(lx, BY + 22, 5, 2, WHITE)

            # Neck + head
            px(30, BY - 2,  10, 10, GOLD)   # neck
            px(34, BY - 8,  14, 14, GOLD)   # head

            # Ears (floppy)
            ear_droop = 2 if frame % 8 < 4 else 0
            px(34, BY - 6,  5, 10 + ear_droop, DARK)   # left ear
            px(44, BY - 6,  4, 8  + ear_droop, DARK)   # right ear

            # Muzzle
            px(44, BY,      6, 6, LIGHT)
            # Nose
            px(48, BY + 1,  3, 3, NOSE)
            # Eye
            px(42, BY - 4,  3, 3, NOSE)
            px(43, BY - 4,  1, 1, WHITE)   # eye shine

            # Tongue (panting when running/playful)
            if state in ("run", "playful") or (state == "walk" and frame % 8 < 4):
                px(46, BY + 5, 3, 5, TONGUE)
                px(47, BY + 8, 2, 2, TONGUE)

        painter.end()


def main():
    # pythonw.exe has no console — redirect errors to a log file next to launcher
    import pathlib, traceback
    log_path = pathlib.Path(__file__).resolve().parent.parent / "pixelmate_error.log"
    try:
        app = QApplication.instance() or QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)

        cfg       = load_config()
        companion = PixelCompanion(cfg)
        companion.show()
        companion.raise_()

        # Spawn dog only if enabled in config behavior (default: True)
        dog = None
        if cfg.get("behavior", {}).get("hasPet", True):
            dog = PixelDog(companion)
            dog.show()
            companion._pet_dog = dog

        app.tray_icon = _setup_tray_icon(app, companion)
        sys.exit(app.exec())
    except Exception:
        log_path.write_text(traceback.format_exc(), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
