# PixelMate Desktop Companion

A lightweight pixel-art desktop companion that lives on your screen, with
idle/walk/sleep/dance animations and a right-click radial menu.

## Features

- **States**: idle, walk, sit, sleep, dance/vibe, coding-aware, click
  reactions, random "peek" glances
- **Right-click radial menu**: force Sleep, Vibe, or Walk at any time
- **Drag-and-drop**: left-click-and-hold to reposition anywhere on screen
- **Throw physics**: drag fast and release to toss the companion — it
  bounces and settles on the floor with simple gravity/friction
- **Real inactivity detection**: actually watches keyboard/mouse activity
  (not just a timer) to decide when to fall asleep
- **System-aware reactions**: tired/droopy eyes + a battery badge when
  your laptop battery is low, a sweat-drop when CPU usage has been high
  for a while
- **Idle speech bubbles**: random one-liners while standing around, so it
  doesn't feel frozen
- **System tray control**: Hide/Show and Quit, from the notification area

All of the above (except the tray and drag/throw, which are always on)
can be toggled per-companion from `behavior` in `config.json` — see
`clickReaction`, `idleSleep`, `idlePeek`, `idleSpeech`, `musicVibe`, and
`vibeDance`.

## Setup (Windows) — two ways to install

### Option A: One-click installer (recommended if you're sharing this with someone else)

If a `PixelMateSetup.exe` has already been built (see "Building the
installer" below), installing is just:

1. Double-click **`PixelMateSetup.exe`**
2. Click through the wizard (Next → Install → Finish)
3. Done — no Python, no console window, ever

On the last page you can check "Launch PixelMate now," and on the options
page you can check "Start PixelMate automatically when I log into
Windows" if you want it to persist across reboots.

### Option B: setup.bat (good for development, requires Python)

1. Make sure [Python 3.10+](https://www.python.org/downloads/) is installed.
   When installing, check **"Add python.exe to PATH"**.
2. Double-click **`setup.bat`**.

This creates an isolated Python environment (`venv/`), installs
dependencies, starts PixelMate immediately, and registers it to
auto-start at login via a shortcut in your Startup folder.

## Building PixelMateSetup.exe (do this once, yourself)

This turns `companion.py` into the single installer file described in
Option A above. You only need to do this once, on your own Windows
machine — the people you share `PixelMateSetup.exe` with don't need
Python, this repo, or any of these build tools.

**How it works, step by step:**

1. **`setup.bat`** (Option B above) sets up a Python virtual environment
   and installs PixelMate's runtime dependencies (PyQt6, psutil, pynput).
2. **`build_exe.bat`** uses [PyInstaller](https://pyinstaller.org/) to
   bundle `companion.py` *and the entire Python interpreter itself* into
   one file: `dist\PixelMate.exe`. This is what makes the end result not
   need Python installed — Python is baked into the .exe.
   - It also runs `make_icon.py` first, which draws the app icon
     (`assets\pixelmate.ico`) at every size Windows needs, purely in code
     (no separate image-editing step).
3. **`build_installer.bat`** uses [Inno Setup](https://jrsoftware.org/isdl.php)
   (free) to wrap `dist\PixelMate.exe` into a proper installer wizard —
   adding the Welcome/Install/Finish screens, the Start Menu entry, the
   optional desktop shortcut, the optional "start at login" registration,
   and a real uninstaller. The script that defines all of this is
   `installer.iss` — open it in a text editor if you want to change the
   app name, version, or what the install wizard offers.
   - Output: `installer_output\PixelMateSetup.exe` — this is the one file
     you actually share with people.

**Commands, in order:**

```powershell
setup.bat
build_exe.bat
build_installer.bat
```

(`build_installer.bat` will tell you where to download Inno Setup from if
it isn't installed yet — it's a small, free, well-known tool, not
anything unusual.)

Re-run just `build_exe.bat` + `build_installer.bat` (skip `setup.bat`)
whenever you change `companion.py` and want to produce an updated
installer — your existing `venv\` is reused.

## Closing PixelMate

PixelMate has no title bar or close button by design — it's controlled from
the **system tray** (the notification area in the bottom-right corner of
your screen, near the clock, where Wi-Fi/Bluetooth/battery icons live). If
you don't see it right away, click the small **^** arrow to show hidden
icons.

**Right-click the PixelMate icon** there for:
- **Hide / Show PixelMate** — temporarily hide it without closing it
- **Quit PixelMate** — close it for this session

You can also left-click (or double-click) the tray icon to quickly toggle
show/hide.

## Stopping auto-start at login

- **If installed via `PixelMateSetup.exe`**: open Windows Settings →
  Apps, find PixelMate, and run its uninstaller — or just delete the
  PixelMate shortcut from your Startup folder
  (`Win+R` → type `shell:startup` → Enter).
- **If installed via `setup.bat`**: run **`uninstall_startup.bat`**. This
  doesn't delete anything else — you can re-run `setup.bat` later to
  re-enable it.

## Manual run (without auto-start)

```powershell
venv\Scripts\python.exe companion.py
```

## Project layout

- `companion.py` — the entire app: rendering, animation, state machine, and
  the system tray integration
- `setup.bat` — one-time dev setup + Windows startup registration
  (Option B)
- `uninstall_startup.bat` — removes the Windows startup entry created by
  `setup.bat`
- `build_exe.bat` — bundles `companion.py` into `dist\PixelMate.exe`
  (requires `setup.bat` to have been run first)
- `build_installer.bat` + `installer.iss` — wraps `dist\PixelMate.exe`
  into the final `PixelMateSetup.exe` installer wizard
- `make_icon.py` — generates `assets\pixelmate.ico`, called automatically
  by `build_exe.bat`
- `PixelMate.spec` — PyInstaller's build configuration
- `config.json` *(optional)* — drop one next to `companion.py` to customize
  the companion's name/traits/behavior; falls back to defaults if absent

