from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager

from .config import Config
from .models import db
from .routes.auth import auth_bp
from .routes.avatars import avatars_bp
from .routes.social import social_bp


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Get the configured origin, defaulting to standard dev port
    frontend_origin = app.config.get("FRONTEND_ORIGIN", "http://localhost:3000")
    origins = [frontend_origin]
    
    # Add 127.0.0.1 variant if localhost is used (and vice-versa) to prevent CORS mismatches
    if "localhost" in frontend_origin:
        origins.append(frontend_origin.replace("localhost", "127.0.0.1"))

    CORS(app, origins=origins, supports_credentials=True)
    JWTManager(app)
    db.init_app(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(avatars_bp, url_prefix="/api/avatars")
    app.register_blueprint(social_bp, url_prefix="/api/social")

    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "pixelmate-api"}

    # Serve uploaded images
    import os
    from flask import send_from_directory
    uploads_dir = os.path.join(os.path.dirname(__file__), "..", "uploads")
    os.makedirs(uploads_dir, exist_ok=True)

    @app.get("/uploads/<path:filename>")
    def serve_upload(filename):
        return send_from_directory(os.path.abspath(uploads_dir), filename)

    with app.app_context():
        db.create_all()

    return app
