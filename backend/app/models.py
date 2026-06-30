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
    google_id  = db.Column(db.String(255), unique=True, nullable=True, index=True)
    username   = db.Column(db.String(32),  unique=True, nullable=True,  index=True)
    bio        = db.Column(db.String(160), nullable=True)
    is_public  = db.Column(db.Boolean,  default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    avatars = db.relationship("Avatar", backref="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False  # Google-only accounts have no password to check against
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id":        self.id,
            "email":     self.email,
            "name":      self.name,
            "username":  self.username,
            "bio":       self.bio,
            "isPublic":  self.is_public,
            "hasUsername": self.username is not None,
        }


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


# ── Social: Post ──────────────────────────────────────────────────────────────
class Post(db.Model):
    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    caption     = db.Column(db.String(500), nullable=True)
    image_url   = db.Column(db.String(1024), nullable=True)   # base64 or external URL
    companion_id= db.Column(db.Integer, db.ForeignKey("avatar.id"), nullable=True)
    created_at  = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    author   = db.relationship("User",   backref=db.backref("posts",    lazy="dynamic"))
    companion= db.relationship("Avatar", backref=db.backref("posts",    lazy="dynamic"))
    likes    = db.relationship("Like",   backref="post", cascade="all, delete-orphan", lazy="dynamic")
    comments = db.relationship("Comment",backref="post", cascade="all, delete-orphan",
                               order_by="Comment.created_at", lazy="dynamic")

    def like_count(self):
        return self.likes.count()

    def to_dict(self, current_user_id=None):
        liked = False
        if current_user_id:
            liked = self.likes.filter_by(user_id=current_user_id).first() is not None
        author = self.author
        preview = None
        if self.companion and self.companion.current_version:
            preview = self.companion.current_version.preview_data
        return {
            "id":           self.id,
            "caption":      self.caption,
            "imageUrl":     self.image_url,
            "createdAt":    self.created_at.isoformat(),
            "likeCount":    self.like_count(),
            "commentCount": self.comments.count(),
            "liked":        liked,
            "author": {
                "id":       author.id,
                "name":     author.name,
                "username": author.username,
                "preview":  preview,
            },
            "companionPreview": preview,
            "companionName":    self.companion.name if self.companion else None,
        }


# ── Social: Like ──────────────────────────────────────────────────────────────
class Like(db.Model):
    id      = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    __table_args__ = (db.UniqueConstraint("user_id", "post_id", name="uq_like"),)


# ── Social: Comment ───────────────────────────────────────────────────────────
class Comment(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    post_id    = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    body       = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    author = db.relationship("User", backref=db.backref("comments", lazy="dynamic"))

    def to_dict(self):
        return {
            "id":        self.id,
            "body":      self.body,
            "createdAt": self.created_at.isoformat(),
            "author": {
                "id":       self.author.id,
                "name":     self.author.name,
                "username": self.author.username,
            },
        }
