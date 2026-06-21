from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    # Nullable because Google Sign-In accounts have no password of their
    # own — they authenticate entirely through Google's verified ID token.
    password_hash = db.Column(db.String(255), nullable=True)
    # Set for accounts created/linked via "Sign in with Google", so we can
    # tell at a glance which users can also use a password (and so a
    # Google-only account can't be hijacked by someone setting a password
    # through some other future feature without first verifying ownership).
    google_id = db.Column(db.String(255), unique=True, nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    avatars = db.relationship("Avatar", backref="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False  # Google-only accounts have no password to check against
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {"id": self.id, "email": self.email, "name": self.name}


class Avatar(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    versions = db.relationship("AvatarVersion", backref="avatar", cascade="all, delete-orphan", order_by="AvatarVersion.version_number")

    @property
    def current_version(self):
        return self.versions[-1] if self.versions else None

    def to_dict(self):
        current = self.current_version
        return {
            "id": self.id,
            "name": self.name,
            "createdAt": self.created_at.isoformat(),
            "updatedAt": self.updated_at.isoformat(),
            "currentVersion": current.version_number if current else None,
            "preview": current.preview_data if current else None,
            "versions": [version.to_dict() for version in self.versions],
        }


class AvatarVersion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    avatar_id = db.Column(db.Integer, db.ForeignKey("avatar.id"), nullable=False)
    version_number = db.Column(db.Integer, nullable=False)
    config = db.Column(db.JSON, nullable=False)
    preview_data = db.Column(db.JSON, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (db.UniqueConstraint("avatar_id", "version_number", name="uq_avatar_version"),)

    def to_dict(self):
        return {
            "id": self.id,
            "versionNumber": self.version_number,
            "config": self.config,
            "preview": self.preview_data,
            "createdAt": self.created_at.isoformat(),
        }
