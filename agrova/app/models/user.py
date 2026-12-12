import hashlib
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from ..extensions import db

def sha(s): return hashlib.sha256(s.encode()).hexdigest()
def utcnow(): return datetime.now(timezone.utc).replace(tzinfo=None)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    profile = db.relationship("FarmerProfile", uselist=False, back_populates="user", cascade="all, delete-orphan")
    sessions = db.relationship("AuthSession", back_populates="user", cascade="all, delete-orphan")

    def set_password(self, pw): self.password_hash = generate_password_hash(pw)  # salted PBKDF2/scrypt via Werkzeug
    def check_password(self, pw): return check_password_hash(self.password_hash, pw)

class AuthSession(db.Model):
    """Server-side session record; the browser only holds a random token."""
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow)
    user = db.relationship("User", back_populates="sessions")

class PasswordReset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    token_hash = db.Column(db.String(64), unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    user = db.relationship("User")
    @staticmethod
    def lifetime(): return timedelta(minutes=30)
