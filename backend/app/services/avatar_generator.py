import base64
import json
import random
import re

from flask import current_app

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:
    genai = None
    genai_types = None


FALLBACK_CONFIG = {
    "hair": "black",
    "glasses": False,
    "outfit": "hoodie",
    "accessory": "none",
    "style": "pixel-classic",
    "palette": ["#1f2937", "#f59e0b", "#22c55e", "#f8fafc"],
}


_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _validate_palette(palette):
    """Accepts a user-submitted palette only if it's a list of well-formed
    #rrggbb hex color strings — this is rendered directly into CSS
    `background` values on the frontend, so anything malformed (wrong
    type, wrong length, non-hex characters) is silently dropped here
    rather than ever reaching the database or the page."""
    if not isinstance(palette, list) or not palette:
        return None
    if not all(isinstance(c, str) and _HEX_COLOR_RE.match(c) for c in palette):
        return None
    return list(palette)


FALLBACK_BEHAVIOR = {
    "hat": "none",
    "scarf": False,
    "cape": False,
    "badge": False,
    "clickReaction": True,
    "reactionTemplate": "expressive",
    "idleSleep": True,
    "idlePeek": True,
    "idleSpeech": True,
    "musicVibe": True,
    "vibeDance": True,
    "hasPet": True,
}


def build_avatar_config(payload, base_config=None, force_variant=False):
    user_choices = {
        "hairStyle": payload.get("hairStyle"),
        "outfit": payload.get("outfit"),
        "glasses": payload.get("glasses"),
        "accessories": payload.get("accessories"),
        "characterStyle": payload.get("characterStyle"),
        "palette": _validate_palette(payload.get("palette")),
    }
    ai_config = _extract_traits_with_gemini(payload) if payload.get("photoDataUrl") else {}
    merged = {**FALLBACK_CONFIG, **(base_config or {}).get("traits", {}), **ai_config}

    if user_choices["hairStyle"]:
        merged["hair"] = user_choices["hairStyle"]
    if user_choices["outfit"]:
        merged["outfit"] = user_choices["outfit"]
    if user_choices["glasses"] is not None:
        merged["glasses"] = bool(user_choices["glasses"])
    if user_choices["accessories"]:
        merged["accessory"] = user_choices["accessories"]
    if user_choices["characterStyle"]:
        merged["style"] = _slug(user_choices["characterStyle"])
    if user_choices["palette"]:
        merged["palette"] = user_choices["palette"]
        # Also persist outfitColor explicitly so companion.py can find it
        # even on a very old runtime that predates the palette support.
        if len(user_choices["palette"]) > 2:
            merged["outfitColor"] = user_choices["palette"][2]
    if force_variant:
        merged["variantSeed"] = random.randint(1000, 9999)

    # Build behavior config from the payload's `behavior` key (sent by the
    # frontend create/edit form). Fall back to the existing config's behavior
    # then to sensible defaults, so a re-generate never silently loses the
    # user's clothing/reaction choices.
    existing_behavior = (base_config or {}).get("behavior", {})
    payload_behavior  = payload.get("behavior") or {}
    behavior = {**FALLBACK_BEHAVIOR, **existing_behavior, **payload_behavior}

    return {
        "name": payload.get("name") or (base_config or {}).get("name") or "Companion",
        "traits": merged,
        "behavior": behavior,
        "states": ["idle", "walk", "sit", "sleep"],
        "transitions": [
            {"from": "idle", "to": "walk", "event": "timer"},
            {"from": "walk", "to": "sit", "event": "timer"},
            {"from": "sit", "to": "sleep", "event": "idle"},
            {"from": "sleep", "to": "idle", "event": "activity"},
        ],
        "preview": _preview_from_traits(merged),
    }


def _parse_data_url(data_url):
    """Split a `data:<mime>;base64,<payload>` string into (mime_type, raw_bytes).
    Returns (None, None) if the string isn't a valid base64 data URL."""
    match = re.match(r"^data:(?P<mime>[\w/+.-]+);base64,(?P<data>.+)$", data_url or "", re.DOTALL)
    if not match:
        return None, None
    try:
        return match.group("mime"), base64.b64decode(match.group("data"))
    except (ValueError, TypeError):
        return None, None


def _extract_traits_with_gemini(payload):
    api_key = current_app.config.get("GEMINI_API_KEY")
    if not api_key or genai is None:
        return {}

    mime_type, image_bytes = _parse_data_url(payload.get("photoDataUrl", ""))
    if not image_bytes:
        return {}

    try:
        client = genai.Client(api_key=api_key)
        prompt = (
            "Extract only visual traits for a pixel-art desktop companion. "
            "Return strict JSON with hair, glasses, outfit, accessory, style, palette. "
            "Do not return code or prose."
        )
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=[
                prompt,
                genai_types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/png"),
            ],
        )
    except Exception:
        # Any Gemini/network failure should never block avatar creation —
        # fall back to the manually-chosen traits instead of 500-ing the
        # whole request (photo-based trait extraction is a nice-to-have).
        current_app.logger.exception("Gemini trait extraction failed; falling back to manual traits.")
        return {}

    try:
        parsed = json.loads(response.text)
    except (TypeError, json.JSONDecodeError, AttributeError):
        return {}
    if not isinstance(parsed, dict):
        return {}
    return {key: parsed[key] for key in parsed if key in FALLBACK_CONFIG}


def _preview_from_traits(traits):
    return {
        "body": traits.get("outfit", "hoodie"),
        "hair": traits.get("hair", "black"),
        "hasGlasses": bool(traits.get("glasses")),
        "accessory": traits.get("accessory", "none"),
        "style": traits.get("style", "pixel-classic"),
        "palette": traits.get("palette", FALLBACK_CONFIG["palette"]),
    }


def _slug(value):
    return str(value).strip().lower().replace(" ", "-")
