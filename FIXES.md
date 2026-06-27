# PixelMate Fixes — Bed Rendering, Pet Visibility, and Outfit Colors

This document outlines all changes made to fix the following issues:

1. **Bed structure broken** — overlapping/malformed isometric bed rendering
2. **Pet too small and distant** — PixelDog was hard to see
3. **Pet toggle missing** — no UI option to spawn/disable pet
4. **Outfit color stuck on green** — custom colors not applying after generation

---

## 1. Bed Rendering Fix (Desktop Runtime)

### Problem
The `_draw_sleeping` method in `companion.py` was drawing TWO complete bed scenes on top of each other:
- A simple pixel-art bed (broken visual)
- An isometric 3D-shaded bed (correct visual)

The first bed drew at the wrong scale and position, creating visual clutter.

### Solution  
**Removed the entire first (broken) bed drawing section** (219 lines), keeping only the isometric version.

**File**: `desktop_runtime/companion.py`  
**Change**: Lines 1290-1508 deleted — removes the Minecraft-style pixel bed and keeps only the ISO helper + ISO bed rendering.

**Result**: Clean isometric bed scene with proper 3-tone wood shading (top/front/side faces).

---

## 2. Pet Size & Proximity Fixes (Desktop Runtime)

### Problems
- `PixelDog` widget was only 48×48 pixels → hard to see  
- `FOLLOW_DIST = 38` → dog sat far from companion's right side  
- Dog wasn't vertically aligned with companion's feet

### Solutions

**a) Increase widget size**  
**File**: `desktop_runtime/companion.py` (line ~1968)
```python
# OLD: self.setFixedSize(48, 48)
# NEW: self.setFixedSize(64, 64)
```

**b) Reduce follow distance**  
**File**: `desktop_runtime/companion.py` (lines ~1950-1951)
```python
# OLD:
FOLLOW_DIST = 38   # horizontal gap
FOLLOW_Y    = 10   # dog sits slightly lower

# NEW:
FOLLOW_DIST = 8    # horizontal gap (close to companion)
FOLLOW_Y    = 6    # dog sits slightly lower than companion (feet level)
```

**c) Adjust dog drawing for larger canvas**  
**File**: `desktop_runtime/companion.py` (line ~1806)
```python
# OLD: BY = 16
# NEW: BY = 22
```
Shifts the dog's body down to better use the 64×64 canvas.

**Result**: Dog is 33% larger, sits directly beside companion (8px gap instead of 38px), and is properly positioned.

---

## 3. Pet Toggle UI (Frontend & Backend)

### Problem
No way to disable the pet on the generation form. Users had to manually edit config.json.

### Solution

**a) Add `hasPet` to BehaviorConfig type**  
**File**: `frontend/components/PixelAvatar.tsx`
```typescript
export type BehaviorConfig = {
  // ... other fields ...
  // Pet companion
  hasPet: boolean;
  // Clothing addons
  hat: "none" | "cap" | "beanie" | "crown";
  // ... rest ...
};
```

**b) Add to DEFAULT_BEHAVIOR in create page**  
**File**: `frontend/app/create/page.tsx`
```typescript
const DEFAULT_BEHAVIOR: BehaviorConfig = {
  // ... other fields ...
  hasPet: true,  // NEW: Pet dog companion (default enabled)
  hat: "none",
  // ... rest ...
};
```

**c) Add UI toggle**  
**File**: `frontend/app/create/page.tsx` (before musicVibe toggle)
```jsx
<BehaviorToggle
  checked={behavior.hasPet}
  onChange={(v) => toggleBehavior("hasPet", v)}
  label="Pet Dog 🐶"
  desc="Spawns a golden retriever companion"
  emoji="🐕"
/>
```

**d) Update backend behavior defaults**  
**Files**: 
- `backend/app/services/avatar_generator.py` — FALLBACK_BEHAVIOR already includes `hasPet: True`
- `backend/app/routes/avatars.py` — Added `hasPet: True` to BEHAVIOR_DEFAULTS in `_patch_config()`

**Result**: Users can toggle pet on/off from the generation form. Pet is enabled by default for new companions.

---

## 4. Outfit Color Fix (Desktop Runtime + Frontend)

### Problem
After selecting a custom outfit color on the generation page, companions would still render with the default green (#22c55e) when launched locally.

### Root Causes

1. **Old configs**: Saved before the outfit color fix was implemented, so `config.json` contained the default green palette.
2. **Palette fallback**: If `palette[2]` wasn't explicitly set, `_colors()` would use the default green.
3. **Stale data**: The `outfitColor` key might exist in `traits` but `palette[2]` wasn't synced.

### Solutions

**a) Prioritize explicit `outfitColor` in companion.py**  
**File**: `desktop_runtime/companion.py` → `_colors()` method
```python
# OLD: Used palette[2] as primary source, outfitColor as fallback
# NEW: Priority order:
#   1. explicit traits["outfitColor"] (most reliable)
#   2. palette[2] (user-set, but might be stale)
#   3. default green (#22c55e)

explicit_outfit = self.traits.get("outfitColor")
if explicit_outfit:
    outfit_color = explicit_outfit
    if len(palette) > 2:
        palette[2] = explicit_outfit  # keep in sync
elif len(palette) > 2:
    outfit_color = palette[2]
else:
    outfit_color = "#22c55e"
```

This ensures old configs with stale `palette[2]` will still work if `outfitColor` is present.

**b) Patch old config.json files on download**  
**File**: `backend/app/routes/avatars.py` → `_patch_config()`

The download route patches stored configs before zipping:
- Syncs `palette[2]` to match `outfitColor` if they differ
- Extracts `outfitColor` from `palette[2]` if not explicit
- Adds missing behavior keys (hat, cape, scarf, badge, hasPet, reactions, etc.)

This ensures even very old saved configs get corrected when downloaded.

**c) Frontend always sends correct palette**  
**File**: `frontend/app/create/page.tsx` (line 76)
```typescript
const palette = ["#12151f", "#f8c14a", outfitColor, "#f6f7ef"];
```
The form builds the palette with user's chosen `outfitColor` at index 2, then sends both `palette` and the full form data to the backend.

**d) Backend generator sets outfitColor explicitly**  
**File**: `backend/app/services/avatar_generator.py` (lines ~68-71)
```python
if user_choices["palette"]:
    merged["palette"] = user_choices["palette"]
    # Persist outfitColor explicitly so companion.py can find it
    if len(user_choices["palette"]) > 2:
        merged["outfitColor"] = user_choices["palette"][2]
```

New companions always have `outfitColor` stored in `traits`.

---

## 5. Fix Script for Existing Companions

**File**: `fix_outfit_colors.py` (new)

A standalone Python script that users can run to fix companions downloaded before these changes.

### Usage
```bash
cd /path/to/companion/  # or anywhere in the companion tree
python fix_outfit_colors.py
```

### What it does
1. Finds all `config.json` files in the current directory tree
2. For each companion:
   - Syncs `palette[2]` to `outfitColor` if they differ
   - Adds missing behavior keys (`hasPet`, reactions, etc.)
   - Creates a `.backup` file before modifying
   - Prints a summary of changes

### Example output
```
Found 3 companion(s).

✅ ./PixelMate-v1/config.json
  Added missing behavior keys: hasPet, clickReaction, idleSleep, idlePeek, idleSpeech, musicVibe, vibeDance
  Synced palette[2] to explicit outfitColor: #ff6b35
  (backup: ./PixelMate-v1/config.json.backup)

✓ ./PixelMate-v2/config.json — no changes needed
✓ ./PixelMate-v3/config.json — no changes needed

============================================================
✅ Fixed 1/3 companion(s)!

Your companions are now ready. The outfit colors should apply
correctly when you next launch them.
============================================================
```

---

## Summary of Changed Files

### Desktop Runtime
- `desktop_runtime/companion.py`
  - Removed 219 lines of duplicate bed rendering
  - Reduced pet follow distance (38 → 8px)
  - Reduced pet vertical offset (10 → 6px)
  - Increased dog widget size (48 → 64px)
  - Adjusted dog body Y position for larger canvas
  - Fixed `_colors()` to prioritize explicit `outfitColor`

### Frontend
- `frontend/components/PixelAvatar.tsx`
  - Added `hasPet: boolean` to BehaviorConfig type
- `frontend/app/create/page.tsx`
  - Added `hasPet: true` to DEFAULT_BEHAVIOR
  - Added pet toggle UI component

### Backend
- `backend/app/services/avatar_generator.py`
  - FALLBACK_BEHAVIOR already includes `hasPet: True`
- `backend/app/routes/avatars.py`
  - Added `hasPet: True` to BEHAVIOR_DEFAULTS in `_patch_config()`

### Utilities
- `fix_outfit_colors.py` (new)
  - Standalone script to patch old companion configs

---

## Testing Checklist

- [ ] **Bed rendering**: Load companion in sleep state → isometric bed looks clean and properly shaded
- [ ] **Pet visibility**: Pet dog is visibly larger and sits close to the companion
- [ ] **Pet toggle**: Toggle pet on/off on create form → config.json includes `hasPet` key
- [ ] **Outfit colors**: 
  - Create companion with custom outfit color → check config.json has both `palette[2]` and `outfitColor`
  - Launch companion → outfit color matches selection (not green)
  - Download companion → re-launch → color persists
- [ ] **Fix script**: Run `fix_outfit_colors.py` on old companion → `hasPet` and `outfitColor` added

---

## Notes for Users

### If your outfit colors are still wrong
1. Run the fix script: `python fix_outfit_colors.py`
2. If that doesn't work, regenerate your companion on the website with a custom outfit color
3. Download the new version — it will have `outfitColor` explicitly stored

### If you want the pet disabled
Toggle "Pet Dog 🐶" off on the generation form before downloading, or manually set `hasPet: false` in your `config.json`.

---

**Date**: June 2026  
**Version**: PixelMate 2.1+
