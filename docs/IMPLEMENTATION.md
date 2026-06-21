# PixelMate Implementation Notes

## Backend

The Flask API uses JWT authentication and SQLite through SQLAlchemy.

Core entities:

- `User`
- `Avatar`
- `AvatarVersion`

Every edit or regeneration creates a new `AvatarVersion`. Downloads are generated from a specific version, so old packages remain reproducible.

## AI Boundary

Gemini is only asked to return strict JSON visual traits:

- hair
- glasses
- outfit
- accessory
- style
- palette

The runtime code is owned by the repository and packaged from `desktop_runtime/`.

## Package Format

Generated ZIP files contain:

```text
runtime/
assets/
config.json
launcher.py
```

`config.json` drives the runtime state machine and visual preview. The MVP runtime draws a procedural pixel character; generated sprite sheets can be dropped into `assets/` later.

## Desktop Runtime

The MVP runtime is Windows-first and uses PyQt6. It creates a transparent, frameless, always-on-top window and enables click-through behavior when `pywin32` is installed.

Initial states:

- idle
- walk
- sit
- sleep

The runtime also includes an early `coding` state triggered by active window title detection for supported editors.
