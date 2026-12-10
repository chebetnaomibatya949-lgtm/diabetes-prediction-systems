from flask import Flask, jsonify, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

from . import auth, db, routes
from .config import BASE_DIR, Config
from .ml_service import ModelUnavailable, PredictionService
from .validators import ValidationError


def create_app(overrides=None):
    app = Flask(__name__, static_folder=str(BASE_DIR / "static"), static_url_path="")
    app.config.from_object(Config)
    if overrides:
        app.config.update(overrides)
    if app.config.get("ON_CLOUD"):
        if app.config["SECRET_KEY"] in ("dev-secret-change-me", "", None) or len(app.config["SECRET_KEY"]) < 24:
            raise RuntimeError("Set a long random SECRET_KEY in the hosting environment variables.")
        # The host's proxy terminates HTTPS; trust its forwarded headers (client IP, https)
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.predictor = PredictionService(app.config["MODEL_PATH"])

    app.register_blueprint(auth.bp)
    app.register_blueprint(routes.bp)
    app.teardown_appcontext(db.close_db)

    @app.after_request
    def finish_transaction(resp):
        from flask import g
        conn = g.get("db")
        if conn is not None:
            conn.commit() if resp.status_code < 400 else conn.rollback()
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Cache-Control"] = "no-store" if resp.mimetype == "application/json" else "no-cache"
        return resp

    @app.errorhandler(ValidationError)
    def on_validation(exc):
        return jsonify(error="Please correct the highlighted fields.", fields=exc.errors), 400

    @app.errorhandler(ModelUnavailable)
    def on_model(exc):
        return jsonify(error=str(exc)), 503

    @app.errorhandler(404)
    def on_404(_e):
        return jsonify(error="Not found."), 404

    @app.errorhandler(Exception)
    def on_error(exc):
        app.logger.exception(exc)
        return jsonify(error="Internal server error."), 500

    @app.get("/")
    def index():
        return send_from_directory(app.static_folder, "index.html")

    return app
