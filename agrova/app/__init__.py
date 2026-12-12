import os, re, secrets
from flask import Flask, g, session, request, abort, redirect, url_for
from config import Config
from .extensions import db

def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    os.makedirs(app.instance_path, exist_ok=True)
    key_file = os.path.join(app.instance_path, "secret.key")
    if not os.path.exists(key_file):
        with open(key_file, "w") as f: f.write(secrets.token_hex(32))
    app.config["SECRET_KEY"] = os.environ.get("AGROVA_SECRET") or open(key_file).read().strip()
    db.init_app(app)
    from .models import AuthSession, sha, utcnow
    from .routes import home, auth, dashboard
    for m in (home, auth, dashboard): app.register_blueprint(m.bp)

    @app.before_request
    def load_user():
        g.user = None
        tok = session.get("sid")
        if tok:
            s = AuthSession.query.filter_by(token_hash=sha(tok)).first()
            if s and s.expires_at > utcnow(): g.user = s.user
            else: session.pop("sid", None)
        if request.method == "POST":   # CSRF protection
            sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not sent or sent != session.get("csrf"): abort(400, "Invalid or missing security token. Reload the page and try again.")

    @app.context_processor
    def inject():
        if "csrf" not in session: session["csrf"] = secrets.token_hex(16)
        from .routes.dashboard import MODULES
        return {"csrf_token": session["csrf"], "user": g.get("user"), "modules": MODULES}

    @app.errorhandler(400)
    @app.errorhandler(404)
    def err(e):
        from flask import render_template
        return render_template("error.html", error=e), e.code

    with app.app_context(): db.create_all()
    return app
