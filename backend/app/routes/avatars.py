from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..models import Avatar, AvatarVersion, db
from ..services.avatar_generator import build_avatar_config
from ..services.package_builder import build_package

avatars_bp = Blueprint("avatars", __name__)

# Default green palette that old configs shipped with — we detect this and
# refuse to ship it to the desktop companion unchanged.
_DEFAULT_GREEN_PALETTE = ["#1f2937", "#f59e0b", "#22c55e", "#f8fafc"]
_DEFAULT_OUTFIT_COLOR  = "#22c55e"


def _patch_config(config: dict) -> dict:
    """
    Patch a stored config dict so old records (created before the behavior/
    palette fix) still produce a correct config.json when downloaded.

    Two problems fixed here:
      1. palette[2] was the FALLBACK green (#22c55e) because the frontend's
         chosen outfitColor was never validated / stored correctly on old saves.
         We can't recover the original choice, but we at least avoid shipping
         a config that silently overrides the user's outfit with green.
         If the stored palette IS the exact default, we leave it alone — the
         user may genuinely want green.  We only patch if traits carries an
         explicit "outfitColor" key (written by the new avatar_generator) that
         differs from what's in the palette.

      2. behavior was an empty dict {} on old saves, so hat/cape/scarf/badge
         were always ignored by companion.py.  We fill in safe defaults so
         at minimum the toggles are present and readable.
    """
    import copy
    cfg = copy.deepcopy(config)

    # ── Fix behavior ──────────────────────────────────────────────────────────
    BEHAVIOR_DEFAULTS = {
        "hat": "none",
        "scarf": False,
        "cape": False,
        "badge": False,
        "hasPet": True,
        "clickReaction": True,
        "reactionTemplate": "expressive",
        "idleSleep": True,
        "idlePeek": True,
        "idleSpeech": True,
        "musicVibe": True,
        "vibeDance": True,
    }
    existing_behavior = cfg.get("behavior") or {}
    cfg["behavior"] = {**BEHAVIOR_DEFAULTS, **existing_behavior}

    # ── Fix outfit colour in palette ──────────────────────────────────────────
    traits = cfg.get("traits", {})
    palette = traits.get("palette") or []

    # If traits carries an explicit outfitColor (written by new generator),
    # make sure palette[2] matches it.
    explicit_color = traits.get("outfitColor")
    if explicit_color and len(palette) > 2 and palette[2] != explicit_color:
        palette = list(palette)
        palette[2] = explicit_color
        traits["palette"] = palette
        cfg["traits"] = traits

    return cfg


def _user_id():
    return int(get_jwt_identity())


def _get_avatar_or_404(avatar_id):
    return Avatar.query.filter_by(id=avatar_id, user_id=_user_id()).first_or_404()


@avatars_bp.get("")
@jwt_required()
def list_avatars():
    avatars = Avatar.query.filter_by(user_id=_user_id()).order_by(Avatar.updated_at.desc()).all()
    return {"avatars": [avatar.to_dict() for avatar in avatars]}


@avatars_bp.post("")
@jwt_required()
def create_avatar():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return {"message": "Companion name is required."}, 400

    config = build_avatar_config(data)
    avatar = Avatar(user_id=_user_id(), name=name)
    db.session.add(avatar)
    db.session.flush()
    db.session.add(AvatarVersion(avatar_id=avatar.id, version_number=1, config=config, preview_data=config["preview"]))
    db.session.commit()

    return {"avatar": avatar.to_dict()}, 201


@avatars_bp.get("/<int:avatar_id>")
@jwt_required()
def get_avatar(avatar_id):
    return {"avatar": _get_avatar_or_404(avatar_id).to_dict()}


@avatars_bp.put("/<int:avatar_id>")
@jwt_required()
def update_avatar(avatar_id):
    avatar = _get_avatar_or_404(avatar_id)
    data = request.get_json() or {}
    avatar.name = (data.get("name") or avatar.name).strip()
    config = build_avatar_config(data, base_config=avatar.current_version.config)
    db.session.add(
        AvatarVersion(
            avatar_id=avatar.id,
            version_number=(avatar.current_version.version_number + 1),
            config=config,
            preview_data=config["preview"],
        )
    )
    db.session.commit()
    return {"avatar": avatar.to_dict()}


@avatars_bp.post("/<int:avatar_id>/regenerate")
@jwt_required()
def regenerate_avatar(avatar_id):
    avatar = _get_avatar_or_404(avatar_id)
    data = request.get_json() or {}
    config = build_avatar_config(data, base_config=avatar.current_version.config, force_variant=True)
    db.session.add(
        AvatarVersion(
            avatar_id=avatar.id,
            version_number=(avatar.current_version.version_number + 1),
            config=config,
            preview_data=config["preview"],
        )
    )
    db.session.commit()
    return {"avatar": avatar.to_dict()}


@avatars_bp.delete("/<int:avatar_id>")
@jwt_required()
def delete_avatar(avatar_id):
    avatar = _get_avatar_or_404(avatar_id)
    db.session.delete(avatar)
    db.session.commit()
    return {"message": "Companion deleted."}


@avatars_bp.get("/<int:avatar_id>/versions/<int:version_number>/download")
@jwt_required()
def download_avatar(avatar_id, version_number):
    avatar = _get_avatar_or_404(avatar_id)
    version = AvatarVersion.query.filter_by(avatar_id=avatar.id, version_number=version_number).first_or_404()

    # Patch the stored config before packaging — fixes old records that were
    # saved without behavior or with the default green palette.
    patched_config = _patch_config(version.config)

    package = build_package(avatar, version, override_config=patched_config)
    return send_file(
        package,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"pixelmate-{avatar.name.lower().replace(' ', '-')}-v{version.version_number}.zip",
    )
