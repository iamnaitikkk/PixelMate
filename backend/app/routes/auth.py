from flask import Blueprint, current_app, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from ..models import User, db

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/signup")
def signup():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    name = (data.get("name") or "").strip()
    password = data.get("password") or ""

    if not email or not name or len(password) < 8:
        return {"message": "Name, email, and an 8+ character password are required."}, 400
    if User.query.filter_by(email=email).first():
        return {"message": "An account with this email already exists."}, 409

    user = User(email=email, name=name)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id))
    return {"token": token, "user": user.to_dict()}, 201


@auth_bp.post("/login")
def login():
    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    user = User.query.filter_by(email=email).first()

    if not user or not user.check_password(password):
        return {"message": "Invalid email or password."}, 401

    token = create_access_token(identity=str(user.id))
    return {"token": token, "user": user.to_dict()}


@auth_bp.post("/google")
def google_signin():
    """Verifies a Google "Sign in with Google" ID token server-side (never
    trust a token's claims without verifying its signature against
    Google's public keys first) and logs the user in — creating a new
    account on first sign-in, or linking the Google identity to an
    existing email/password account if one already exists for that email."""
    data = request.get_json() or {}
    credential = data.get("credential") or ""

    client_id = current_app.config.get("GOOGLE_CLIENT_ID")
    if not client_id:
        return {"message": "Google Sign-In is not configured on this server."}, 503
    if not credential:
        return {"message": "Missing Google credential."}, 400

    try:
        # verify_oauth2_token checks the token's signature against Google's
        # public keys, its expiry, and that it was issued for *this* app
        # (the audience check below) — this is what makes it safe to trust
        # the email/name claims that come back from it.
        claims = google_id_token.verify_oauth2_token(
            credential, google_requests.Request(), client_id
        )
    except ValueError:
        # Malformed token, bad signature, wrong audience, expired, etc.
        return {"message": "Invalid or expired Google credential."}, 401
    except Exception:
        # Covers transport-level failures (e.g. this server couldn't reach
        # Google's certificate endpoint) — a network hiccup shouldn't look
        # like a generic server crash to the user.
        current_app.logger.exception("Could not verify Google credential (network/transport error).")
        return {"message": "Could not verify your Google sign-in right now. Please try again."}, 503

    if not claims.get("email_verified", False):
        return {"message": "Google account email is not verified."}, 401

    email = (claims.get("email") or "").strip().lower()
    name = (claims.get("name") or email.split("@")[0] or "Companion User").strip()
    google_id = claims.get("sub")  # Google's stable, unique user ID

    user = User.query.filter_by(google_id=google_id).first()
    if not user:
        # No account linked to this Google ID yet — check if an existing
        # email/password account uses the same email, and link them rather
        # than creating a duplicate account for the same person.
        user = User.query.filter_by(email=email).first()
        if user:
            user.google_id = google_id
        else:
            user = User(email=email, name=name, google_id=google_id)
        db.session.add(user)
        db.session.commit()

    token = create_access_token(identity=str(user.id))
    return {"token": token, "user": user.to_dict()}


@auth_bp.get("/me")
@jwt_required()
def me():
    user = User.query.get_or_404(int(get_jwt_identity()))
    return {"user": user.to_dict()}
