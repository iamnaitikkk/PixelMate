import json
import math
import random
import sys
import time
from pathlib import Path

import psutil
from PyQt6.QtCore import QPoint, QPointF, QTimer, Qt
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap, QRadialGradient, QBrush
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
        if mouse:
            l = mouse.Listener(on_move=self._mark_activity, on_click=self._mark_activity)
            l.daemon = True
            l.start()
            self._listeners.append(l)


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

        # Radial wheel state
        self.wheel_open    = False
        self.wheel_center  = QPoint(0, 0)
        self.wheel_hover   = None   # which option index is hovered
        self.wheel_options = [
            {"id": "sleep", "label": "Sleep", "emoji": "😴"},
            {"id": "music", "label": "Vibe",  "emoji": "🎵"},
            {"id": "walk",  "label": "Walk",  "emoji": "🚶"},
        ]

        # Sleep breathing / arm twitch animation phase
        self.sleep_phase = 0.0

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
        self.state            = new_state
        self.frame            = 0
        self.state_entered_at = time.time()

        # Keep the window fully on-screen across state changes (without
        # forcing it to any particular position) — this only matters if the
        # companion was somehow positioned partially off-screen, e.g. after
        # a multi-monitor change. A manual drag placement (anywhere on
        # screen, including up in the air) is always respected — sleep
        # included, so the companion sleeps wherever it currently is rather
        # than jumping down to the floor.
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

    # ── state machine ─────────────────────────────────────────────────────────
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
            "idle":   "walk",
            "walk":   "sit",
            "sit":    "idle",
            "coding": "idle",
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
            self._set_state("idle")
            return

        if choice == "sleep":
            self.manual_override = "sleep"
            self._set_state("sleep")
        elif choice == "music":
            self.manual_override = "music"
            self._set_state("music")
        elif choice == "walk":
            self.manual_override = "walk"
            self._set_state("walk")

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

            if self.state == "music":
                bounce  = int(math.sin(self.frame / 8 * math.pi * 2) * 4)
                base_y  = self._screen_geometry().bottom() - SPRITE_FEET_Y_PX - GROUND_OFFSET_PX
                self.move(self.x(), base_y + bounce)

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

        # ── SLEEP: draw character lying down on a bed ──────────────────────────
        if self.state == "sleep":
            self._draw_sleeping(painter, colors, scale)
            if self.wheel_open:
                self._draw_wheel(painter, colors)
            return

        # ── Normal vertical sprite ─────────────────────────────────────────────
        bob = 1 if self.frame % 4 in [1, 2] and self.state in ("walk", "coding", "music") else 0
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
        self._rect(painter, ox + 2, oy + 6,  20, 8,  colors["hair"], scale)

        # Outfit
        if self.state == "music":
            beat_colors  = ["#ff6b6b", "#ffd93d", "#6bcb77", "#4d96ff"]
            outfit_color = beat_colors[self.music_beat % 4]
        else:
            outfit_color = colors["outfit"]
        self._rect(painter, ox + 4, oy + 24, 16, 18, outfit_color, scale)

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
        elif self.system.battery_low:
            # Tired/droopy eyes — thin horizontal slits instead of the
            # normal alert square eyes, echoing the "half-asleep" look
            # without going all the way to the dedicated sleep animation.
            self._rect(painter, ox + 7,  eye_y + 1, 4, 1, colors["ink"], scale)
            self._rect(painter, ox + 15, eye_y + 1, 4, 1, colors["ink"], scale)
        else:
            self._rect(painter, ox + 8,  eye_y, 2, 2, colors["ink"], scale)
            self._rect(painter, ox + 16, eye_y, 2, 2, colors["ink"], scale)

        if self.traits.get("glasses"):
            self._rect(painter, ox + 6,  eye_y - 1, 6, 4, colors["ink"], scale)
            self._rect(painter, ox + 14, eye_y - 1, 6, 4, colors["ink"], scale)
            self._rect(painter, ox + 12, eye_y,     2, 1, colors["ink"], scale)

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
        leg_offset = 2 if self.frame % 2 and self.state in ("walk", "music") else 0
        self._rect(painter, ox + 5,  oy + 42, 6, 10 + leg_offset, colors["pants"], scale)
        self._rect(painter, ox + 15, oy + 42, 6, 10 - leg_offset, colors["pants"], scale)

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

        # Radial wheel renders on top of everything, regardless of state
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
            "sleep": ("#6366f1", "#818cf8", "#e0e7ff"),  # indigo
            "music": ("#f97316", "#fb923c", "#fed7aa"),  # orange
            "walk":  ("#10b981", "#34d399", "#d1fae5"),  # emerald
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

    def _draw_sleeping(self, painter: QPainter, colors: dict, scale: int):
        """Draw the character lying on a cozy bed, with visible arms resting
        on the blanket, a folded pillow, and a gentle breathing-chest
        animation. Layered back-to-front: frame -> mattress -> body ->
        blanket (covers lower body only) -> arms/head on top -> Zzz."""
        s = scale // 2  # half-scale for this wider horizontal layout

        bed_w   = 124
        bed_h   = 52
        ox      = (WIDGET_W - bed_w * s) // (2 * s)   # unscaled left edge, centered
        floor_y = WIDGET_H - 26                        # unscaled bottom anchor
        bed_top = floor_y - bed_h

        # ── Palette (harmonized warm-wood + soft-teal bedding) ──────────────
        frame_color    = "#8b5e3c"   # warm wood frame
        frame_shade    = "#6e4a2e"   # darker wood for legs/shadow edges
        sheet_color    = "#3f6b73"   # soft teal mattress/sheet
        sheet_shade    = "#345a61"   # darker teal for a subtle fold line
        blanket_color  = "#e8a33d"   # warm amber blanket, contrasts the teal sheet
        blanket_shade  = "#cf8a28"   # blanket fold shading
        pillow_color   = "#fdf6ec"
        pillow_shade   = "#ecdfc8"

        # ── Bed legs (small feet under the frame) ───────────────────────────
        self._rect(painter, ox + 4,         floor_y + 4, 4, 8, frame_shade, s)
        self._rect(painter, ox + bed_w - 8, floor_y + 4, 4, 8, frame_shade, s)

        # ── Frame outline (slightly larger than mattress, behind it) ───────
        self._rect(painter, ox - 2, bed_top - 2, bed_w + 4, bed_h + 6, frame_color, s)
        # Headboard (tall panel on the right side)
        self._rect(painter, ox + bed_w - 6, bed_top - 18, 8, bed_h + 22, frame_color, s)
        self._rect(painter, ox + bed_w - 6, bed_top - 18, 2, bed_h + 22, frame_shade, s)

        # ── Mattress / sheet ─────────────────────────────────────────────--
        self._rect(painter, ox, bed_top, bed_w, bed_h, sheet_color, s)
        self._rect(painter, ox, bed_top + bed_h - 3, bed_w, 3, sheet_shade, s)  # bottom fold shadow

        # ── Pillow (near the headboard), with a soft fold crease ───────────
        pillow_x, pillow_y, pillow_w, pillow_h = ox + bed_w - 32, bed_top - 6, 28, 18
        self._rect(painter, pillow_x, pillow_y, pillow_w, pillow_h, pillow_color, s)
        self._rect(painter, pillow_x + 4, pillow_y + pillow_h - 4, pillow_w - 8, 2, pillow_shade, s)

        # ── Breathing animation ──────────────────────────────────────────--
        breath = int(2 * math.sin(self.sleep_phase * 1.6))   # slow chest rise/fall

        body_y = bed_top + 6

        # Legs under the foot of the bed (drawn first; fully hidden under
        # the blanket which is drawn next)
        self._rect(painter, ox + 8,  body_y + 20, 16, 10, colors["pants"], s)
        self._rect(painter, ox + 26, body_y + 20, 16, 10, colors["pants"], s)

        # Torso (rises/falls slightly with breathing)
        self._rect(painter, ox + 8, body_y + breath, 44, 20 - breath, colors["outfit"], s)

        # Head on the pillow
        head_x, head_y = ox + bed_w - 30, bed_top - 4
        self._rect(painter, head_x, head_y, 20, 16, colors["skin"], s)
        # Hair
        self._rect(painter, head_x - 2, head_y - 3, 22, 8, colors["hair"], s)
        # Closed eyes (peaceful horizontal lines)
        self._rect(painter, head_x + 4,  head_y + 8, 4, 1, colors["ink"], s)
        self._rect(painter, head_x + 12, head_y + 8, 4, 1, colors["ink"], s)
        # Small content smile
        self._rect(painter, head_x + 8, head_y + 11, 4, 1, colors["ink"], s)

        # ── Blanket draped over the legs/lower body only, stopping below
        # the chest so the torso color and the resting arms stay visible
        # above it (this is what makes the pose read as "sleeping" rather
        # than "blanket covering everything"). ─────────────────────────────
        blanket_y = body_y + 18
        blanket_h = floor_y - blanket_y - 2
        self._rect(painter, ox + 4, blanket_y, 48, blanket_h, blanket_color, s)
        self._rect(painter, ox + 4, blanket_y, 48, 3, blanket_shade, s)            # top fold line
        self._rect(painter, ox + 16, blanket_y + 6, 3, blanket_h - 10, blanket_shade, s)  # crease
        self._rect(painter, ox + 30, blanket_y + 6, 3, blanket_h - 10, blanket_shade, s)  # crease

        # Arms resting on top of the blanket's edge, right at the chest —
        # drawn last so they're unmistakably on top, not buried under it.
        arm_y = body_y + 8 + breath
        self._rect(painter, ox + 6,  arm_y, 12, 7, colors["skin"], s)
        self._rect(painter, ox + 34, arm_y, 12, 7, colors["skin"], s)
        self._rect(painter, ox + 6,  arm_y + 6, 12, 1, colors["skin_shade"], s)
        self._rect(painter, ox + 34, arm_y + 6, 12, 1, colors["skin_shade"], s)

        # Ground shadow under the bed
        self._rect(painter, ox - 4, floor_y + 12, bed_w + 8, 2, "#00000022", s)

        # ── Zzz floating above the headboard ─────────────────────────────--
        painter.setPen(QColor(colors["ink"]))
        font = painter.font()
        font.setBold(True)

        zzz_drift = math.sin(self.sleep_phase * 0.8) * 3
        base_x = (ox + bed_w + 4) * s
        base_y = (bed_top - 16) * s

        font.setPointSize(12)
        painter.setFont(font)
        painter.drawText(int(base_x + zzz_drift), int(base_y), "Z")
        font.setPointSize(9)
        painter.setFont(font)
        painter.drawText(int(base_x + 15 + zzz_drift), int(base_y - 11), "z")
        font.setPointSize(7)
        painter.setFont(font)
        painter.drawText(int(base_x + 26 + zzz_drift), int(base_y - 20), "z")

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
        return {
            "hair":       palette[0],
            "skin":       "#f2c6a0",
            "skin_shade": "#e0a87a",
            "outfit":     palette[2] if len(palette) > 2 else "#22c55e",
            "pants":      "#334155",
            "ink":        "#0f172a",
            "hat":        palette[1] if len(palette) > 1 else "#f59e0b",
            "hat_accent": palette[0],
            "cape":       palette[0],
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
        return json.loads(config_path.read_text(encoding="utf-8"))
    return {"name": "PixelMate", "traits": {}, "behavior": {}}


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
        if companion.isVisible():
            companion.hide()
            toggle_action.setText("Show PixelMate")
        else:
            companion.show()
            toggle_action.setText("Hide PixelMate")

    toggle_action.triggered.connect(toggle_visibility)
    menu.addAction(toggle_action)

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


def main():
    app = QApplication(sys.argv)

    # Keep running in the tray even if the companion window is hidden —
    # without this, hiding the window (rather than quitting) would end the
    # whole process the moment the last visible window closes.
    app.setQuitOnLastWindowClosed(False)

    companion = PixelCompanion(load_config())
    companion.show()

    # Keep a reference on the app object so the tray icon and its menu
    # aren't garbage-collected (PyQt does not keep non-widget objects like
    # QSystemTrayIcon alive on their own).
    app.tray_icon = _setup_tray_icon(app, companion)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
