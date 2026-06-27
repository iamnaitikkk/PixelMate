#!/usr/bin/env python3
"""
Fix Outfit Color Script for PixelMate Companions

This script fixes a known issue where companion outfits were stuck on a default
green color (#22c55e) even after changing them on the generate page.

Usage:
  python fix_outfit_colors.py

The script will:
1. Find all config.json files in the current directory tree
2. Detect if a companion has the default green outfit
3. Upgrade the behavior dict with missing keys (hasPet, reactions, etc.)
4. Ensure outfitColor is explicitly set and synced with palette[2]
5. Create backups before modifying files
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, Any


# Safe default palette (from FALLBACK_CONFIG)
DEFAULT_PALETTE = ["#1f2937", "#f59e0b", "#22c55e", "#f8fafc"]
DEFAULT_GREEN = "#22c55e"

# Modern behavior defaults (should be present on all companions)
EXPECTED_BEHAVIOR = {
    "hat": "none",
    "scarf": False,
    "cape": False,
    "badge": False,
    "hasPet": True,  # NEW: Pet dog companion
    "clickReaction": True,
    "reactionTemplate": "expressive",
    "idleSleep": True,
    "idlePeek": True,
    "idleSpeech": True,
    "musicVibe": True,
    "vibeDance": True,
}


def patch_config(config: Dict[str, Any]) -> tuple[Dict[str, Any], list[str]]:
    """
    Patch a config dict to fix outfit colors and ensure all behavior keys exist.
    
    Returns: (patched_config, list_of_changes_made)
    """
    changes = []
    config = dict(config)  # shallow copy
    
    # ── Fix behavior dict ──────────────────────────────────────────────────
    existing_behavior = config.get("behavior") or {}
    new_behavior = {**EXPECTED_BEHAVIOR, **existing_behavior}
    
    missing_keys = set(EXPECTED_BEHAVIOR.keys()) - set(existing_behavior.keys())
    if missing_keys:
        config["behavior"] = new_behavior
        changes.append(f"  Added missing behavior keys: {', '.join(sorted(missing_keys))}")
    
    # ── Fix outfit color ───────────────────────────────────────────────────
    traits = config.get("traits") or {}
    palette = traits.get("palette") or DEFAULT_PALETTE[:]
    outfit_color = traits.get("outfitColor")
    
    # Problem: old config had palette[2] = green but user had chosen a different color.
    # If we don't have an explicit outfitColor key, assume palette[2] is correct.
    # If we DO have outfitColor, sync palette[2] to match it.
    
    if outfit_color and palette[2] != outfit_color:
        # User had set a custom outfitColor, but palette[2] didn't match
        palette = list(palette)
        palette[2] = outfit_color
        traits["palette"] = palette
        config["traits"] = traits
        changes.append(f"  Synced palette[2] to explicit outfitColor: {outfit_color}")
    elif not outfit_color and palette[2] != DEFAULT_GREEN:
        # palette[2] was manually set to something other than green, make it explicit
        outfit_color = palette[2]
        traits["outfitColor"] = outfit_color
        config["traits"] = traits
        changes.append(f"  Extracted outfit color from palette[2]: {outfit_color}")
    
    # Ensure outfitColor is always present going forward
    if not outfit_color:
        traits = dict(traits)  # copy
        traits["outfitColor"] = DEFAULT_GREEN
        config["traits"] = traits
        changes.append(f"  Set explicit outfitColor (none found): {DEFAULT_GREEN}")
    
    return config, changes


def find_config_files() -> list[Path]:
    """Find all config.json files in current directory tree."""
    configs = []
    for root, dirs, files in os.walk("."):
        # Skip common ignore dirs
        dirs[:] = [d for d in dirs if d not in {".git", "__pycache__", "node_modules", "venv"}]
        if "config.json" in files:
            configs.append(Path(root) / "config.json")
    return sorted(configs)


def backup_file(path: Path) -> Path:
    """Create a backup of the file, return backup path."""
    backup = path.with_stem(f"{path.stem}.backup")
    counter = 1
    while backup.exists():
        backup = path.with_stem(f"{path.stem}.backup.{counter}")
        counter += 1
    with open(path, "r") as f:
        with open(backup, "w") as b:
            b.write(f.read())
    return backup


def process_file(path: Path) -> bool:
    """
    Process a single config.json file.
    Returns True if changes were made, False otherwise.
    """
    try:
        with open(path, "r") as f:
            config = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"⚠️  Could not read {path}: {e}")
        return False
    
    patched, changes = patch_config(config)
    
    if not changes:
        print(f"✓ {path} — no changes needed")
        return False
    
    # Create backup and write patched version
    backup = backup_file(path)
    try:
        with open(path, "w") as f:
            json.dump(patched, f, indent=2)
        print(f"✅ {path}")
        for change in changes:
            print(change)
        print(f"   (backup: {backup})")
        return True
    except IOError as e:
        print(f"❌ Could not write {path}: {e}")
        return False


def main():
    configs = find_config_files()
    
    if not configs:
        print("No config.json files found in current directory.")
        sys.exit(1)
    
    print(f"Found {len(configs)} companion(s).\n")
    
    patched_count = 0
    for config_path in configs:
        if process_file(config_path):
            patched_count += 1
    
    print(f"\n{'='*60}")
    if patched_count:
        print(f"✅ Fixed {patched_count}/{len(configs)} companion(s)!")
        print("\nYour companions are now ready. The outfit colors should apply")
        print("correctly when you next launch them.")
    else:
        print(f"✓ All {len(configs)} companion(s) are up to date.")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
