import os
from flask import Flask, redirect, render_template, request, send_from_directory, url_for

from .config import DevelopmentConfig, ProductionConfig
from .extensions import csrf, db, login_manager, migrate
from .models import User
from .services.audit_log import log_action


def create_app() -> Flask:
    app = Flask(__name__, instance_relative_config=True)

    # Use a simple, explicit env switch (Flask 3 friendly)
    # Local: default development
    # PythonAnywhere: set EVENTHUB_ENV=production in Web app env vars
    env = os.getenv("EVENTHUB_ENV", "development").lower()
    if env == "production":
        app.config.from_object(ProductionConfig)
    else:
        app.config.from_object(DevelopmentConfig)

    # Init extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def load_user(user_id: str):
        return db.session.get(User, int(user_id))

    # Blueprints
    from .routes.auth import auth_bp
    from .routes.api import api_bp
    from .routes.events import events_bp
    from .routes.logs import bp as logs_bp  # ✅新增：Logs 蓝图

    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(logs_bp)  # ✅新增：注册 Logs 路由

    @app.get("/")
    def home():
        return redirect(url_for("events.list_events"))

    # Serve favicon from /static to avoid noisy /favicon.ico 404 requests
    @app.get("/favicon.ico")
    def favicon():
        return send_from_directory(
            app.static_folder,
            "favicon.ico",
            mimetype="image/vnd.microsoft.icon",
        )

    # Error handlers with numeric titles (good rubric evidence)
    @app.errorhandler(400)
    def bad_request(err):
        try:
            log_action("error_400", extra={"error": str(err)})
        except Exception:
            pass
        return (
            render_template(
                "errors/400.html",
                reason="Bad request",
                detail="Your request could not be processed (e.g. missing CSRF token).",
            ),
            400,
        )

    @app.errorhandler(403)
    def forbidden(err):
        try:
            log_action("error_403", extra={"error": str(err)})
        except Exception:
            pass
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(err):
        try:
            log_action("error_404", extra={"path": request.path})
        except Exception:
            pass
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(err):
        try:
            log_action("error_500", extra={"error": str(err)})
        except Exception:
            pass
        return render_template("errors/500.html"), 500

    # CLI seed tags (optional but good for demo)
    @app.cli.command("seed_tags")
    def seed_tags():
        from .models import Tag

        default = [
            "Networking",
            "Tech",
            "Sports",
            "Music",
            "Arts",
            "Career",
            "Study",
            "Gaming",
            "Health",
            "Food",
        ]
        existing = {t.name.lower() for t in Tag.query.all()}
        added = 0
        for name in default:
            if name.lower() not in existing:
                db.session.add(Tag(name=name))
                added += 1
        db.session.commit()
        print(f"Seeded tags: {added}")

    return app
