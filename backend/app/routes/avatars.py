from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..models import Avatar, AvatarVersion, db
from ..services.avatar_generator import build_avatar_config
from ..services.package_builder import build_package

avatars_bp = Blueprint("avatars", __name__)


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
    package = build_package(avatar, version)
    return send_file(
        package,
        mimetype="application/zip",
        as_attachment=True,
        download_name=f"pixelmate-{avatar.name.lower().replace(' ', '-')}-v{version.version_number}.zip",
    )
