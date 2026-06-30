"""Social routes: feed, posts, likes, comments."""
import base64, os, uuid
from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request

from ..models import Avatar, Comment, Like, Post, User, db

social_bp = Blueprint("social", __name__)

UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _current_uid():
    try:
        verify_jwt_in_request(optional=True)
        uid = get_jwt_identity()
        return int(uid) if uid else None
    except Exception:
        return None


# ── Feed ──────────────────────────────────────────────────────────────────────
@social_bp.get("/feed")
def feed():
    """Public feed — latest posts, newest first."""
    page    = int(request.args.get("page", 1))
    per     = min(int(request.args.get("per", 12)), 30)
    uid     = _current_uid()
    posts   = (Post.query
               .order_by(Post.created_at.desc())
               .paginate(page=page, per_page=per, error_out=False))
    return {
        "posts":   [p.to_dict(uid) for p in posts.items],
        "total":   posts.total,
        "pages":   posts.pages,
        "page":    page,
    }


# ── Create post ───────────────────────────────────────────────────────────────
@social_bp.post("/posts")
@jwt_required()
def create_post():
    uid  = int(get_jwt_identity())
    data = request.get_json() or {}

    caption      = (data.get("caption") or "").strip()[:500]
    image_b64    = data.get("imageB64")          # optional base64 image
    companion_id = data.get("companionId")        # optional

    if not caption and not image_b64:
        return {"message": "Post needs a caption or image"}, 400

    image_url = None
    if image_b64:
        # Strip data URI prefix if present
        if "," in image_b64:
            image_b64 = image_b64.split(",", 1)[1]
        try:
            raw  = base64.b64decode(image_b64)
            fname = f"{uuid.uuid4().hex}.jpg"
            path  = os.path.join(UPLOAD_DIR, fname)
            with open(path, "wb") as f:
                f.write(raw)
            image_url = f"/uploads/{fname}"
        except Exception:
            return {"message": "Invalid image data"}, 400

    # Verify companion belongs to user
    if companion_id:
        av = Avatar.query.filter_by(id=companion_id, user_id=uid).first()
        if not av:
            companion_id = None

    post = Post(user_id=uid, caption=caption or None,
                image_url=image_url, companion_id=companion_id)
    db.session.add(post)
    db.session.commit()
    return post.to_dict(uid), 201


# ── Single post ───────────────────────────────────────────────────────────────
@social_bp.get("/posts/<int:post_id>")
def get_post(post_id):
    uid  = _current_uid()
    post = Post.query.get_or_404(post_id)
    return post.to_dict(uid)


# ── Delete post ───────────────────────────────────────────────────────────────
@social_bp.delete("/posts/<int:post_id>")
@jwt_required()
def delete_post(post_id):
    uid  = int(get_jwt_identity())
    post = Post.query.get_or_404(post_id)
    if post.user_id != uid:
        return {"message": "Not your post"}, 403
    db.session.delete(post)
    db.session.commit()
    return {"ok": True}


# ── Like / Unlike ─────────────────────────────────────────────────────────────
@social_bp.post("/posts/<int:post_id>/like")
@jwt_required()
def toggle_like(post_id):
    uid  = int(get_jwt_identity())
    post = Post.query.get_or_404(post_id)
    existing = Like.query.filter_by(user_id=uid, post_id=post_id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        return {"liked": False, "likeCount": post.like_count()}
    like = Like(user_id=uid, post_id=post_id)
    db.session.add(like)
    db.session.commit()
    return {"liked": True, "likeCount": post.like_count()}


# ── Comments ──────────────────────────────────────────────────────────────────
@social_bp.get("/posts/<int:post_id>/comments")
def get_comments(post_id):
    Post.query.get_or_404(post_id)
    page     = int(request.args.get("page", 1))
    per      = min(int(request.args.get("per", 20)), 50)
    comments = (Comment.query
                .filter_by(post_id=post_id)
                .order_by(Comment.created_at.asc())
                .paginate(page=page, per_page=per, error_out=False))
    return {
        "comments": [c.to_dict() for c in comments.items],
        "total":    comments.total,
        "pages":    comments.pages,
    }


@social_bp.post("/posts/<int:post_id>/comments")
@jwt_required()
def add_comment(post_id):
    uid  = int(get_jwt_identity())
    Post.query.get_or_404(post_id)
    data = request.get_json() or {}
    body = (data.get("body") or "").strip()[:500]
    if not body:
        return {"message": "Comment cannot be empty"}, 400
    comment = Comment(user_id=uid, post_id=post_id, body=body)
    db.session.add(comment)
    db.session.commit()
    return comment.to_dict(), 201


@social_bp.delete("/posts/<int:post_id>/comments/<int:comment_id>")
@jwt_required()
def delete_comment(post_id, comment_id):
    uid     = int(get_jwt_identity())
    comment = Comment.query.filter_by(id=comment_id, post_id=post_id).first_or_404()
    if comment.user_id != uid:
        return {"message": "Not your comment"}, 403
    db.session.delete(comment)
    db.session.commit()
    return {"ok": True}


# ── User posts ────────────────────────────────────────────────────────────────
@social_bp.get("/users/<username>/posts")
def user_posts(username):
    uid  = _current_uid()
    user = User.query.filter_by(username=username).first_or_404()
    if not user.is_public:
        return {"message": "Private profile"}, 403
    page  = int(request.args.get("page", 1))
    per   = min(int(request.args.get("per", 12)), 30)
    posts = (Post.query
             .filter_by(user_id=user.id)
             .order_by(Post.created_at.desc())
             .paginate(page=page, per_page=per, error_out=False))
    return {
        "posts": [p.to_dict(uid) for p in posts.items],
        "total": posts.total,
        "pages": posts.pages,
    }
