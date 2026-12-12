import os
BASE = os.path.abspath(os.path.dirname(__file__))

class Config:
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///" + os.path.join(BASE, "instance", "agrova.db"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("AGROVA_HTTPS") == "1"  # set AGROVA_HTTPS=1 behind HTTPS
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 30
    SESSION_HOURS = 8            # normal login lifetime
    REMEMBER_DAYS = 30           # "Remember me" lifetime
    # No email service is configured, so password-reset links are shown on screen.
    # Turn this off (and add email sending) before any real deployment.
    SHOW_RESET_LINK = os.environ.get("AGROVA_SHOW_RESET_LINK", "1") == "1"
