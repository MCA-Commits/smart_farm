import re, secrets
from datetime import timedelta
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, g, current_app
from sqlalchemy.exc import IntegrityError
from ..extensions import db
from ..models import User, AuthSession, PasswordReset, FarmerProfile, Farm, seed_sample, sha, utcnow

bp = Blueprint("auth", __name__)
EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

def login_required(f):
    @wraps(f)
    def w(*a, **k):
        if not g.user:
            flash("Please log in to open your dashboard.", "error")
            return redirect(url_for("auth.login", next=request.path))
        return f(*a, **k)
    return w

def pw_error(p):
    if len(p) < 8 or not (re.search("[a-z]", p) and re.search("[A-Z]", p) and re.search(r"\d", p)):
        return "Use 8+ characters with upper and lower case letters and a number."

def start_session(user, remember):
    tok = secrets.token_urlsafe(32)
    life = timedelta(days=current_app.config["REMEMBER_DAYS"]) if remember else timedelta(hours=current_app.config["SESSION_HOURS"])
    db.session.add(AuthSession(user_id=user.id, token_hash=sha(tok), expires_at=utcnow() + life))
    db.session.commit()
    session.clear(); session["sid"] = tok; session.permanent = bool(remember)

def safe_next(n): return n if n and n.startswith("/") and not n.startswith("//") else url_for("dashboard.index")

@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user: return redirect(url_for("dashboard.index"))
    errors, form = {}, request.form
    if request.method == "POST":
        email, pw = form.get("email", "").strip().lower(), form.get("password", "")
        if not EMAIL.match(email): errors["email"] = "Enter a valid email like name@example.com."
        if not pw: errors["password"] = "Enter your password."
        if not errors:
            u = User.query.filter_by(email=email).first()
            if u and u.check_password(pw):
                start_session(u, form.get("remember"))
                flash(f"Welcome back, {u.name.split()[0]}!", "ok")
                return redirect(safe_next(request.args.get("next")))
            errors["password"] = "Email or password is incorrect."
    return render_template("login.html", errors=errors, form=form)

@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.user: return redirect(url_for("dashboard.index"))
    errors, form = {}, request.form
    if request.method == "POST":
        name, email, phone = form.get("name", "").strip(), form.get("email", "").strip().lower(), re.sub(r"[\s-]", "", form.get("phone", ""))
        pw, loc, farm = form.get("password", ""), form.get("location", "").strip(), form.get("farm", "").strip()
        if len(name) < 2: errors["name"] = "Enter your full name."
        if not EMAIL.match(email): errors["email"] = "Enter a valid email like name@example.com."
        if not re.fullmatch(r"\+?\d{10,14}", phone): errors["phone"] = "Enter a valid phone number (10–14 digits)."
        if pw_error(pw): errors["password"] = pw_error(pw)
        if pw != form.get("confirm", ""): errors["confirm"] = "Passwords do not match."
        if not loc: errors["location"] = "Enter your farm location."
        if not form.get("terms"): errors["terms"] = "Accept the Terms and Conditions to continue."
        if not errors and User.query.filter_by(email=email).first(): errors["email"] = "An account with this email already exists. Try logging in."
        if not errors:
            try:
                u = User(name=name, email=email, phone=phone); u.set_password(pw)
                u.profile = FarmerProfile(location=loc)
                u.profile.farm = Farm(name=farm or f"{name.split()[0]}'s Farm", location=loc)
                seed_sample(u.profile.farm)
                db.session.add(u); db.session.commit()
            except IntegrityError:
                db.session.rollback(); errors["email"] = "An account with this email already exists. Try logging in."
            else:
                start_session(u, False)
                flash("Account created. Welcome to Agrova!", "ok")
                return redirect(url_for("dashboard.index"))
    return render_template("register.html", errors=errors, form=form)

@bp.route("/logout", methods=["POST"])
def logout():
    tok = session.get("sid")
    if tok: AuthSession.query.filter_by(token_hash=sha(tok)).delete(); db.session.commit()
    session.clear(); flash("You have been logged out.", "ok")
    return redirect(url_for("home.index"))

@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    errors = {}
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not EMAIL.match(email): errors["email"] = "Enter a valid email like name@example.com."
        else:
            u = User.query.filter_by(email=email).first()
            if u:
                tok = secrets.token_urlsafe(32)
                db.session.add(PasswordReset(user_id=u.id, token_hash=sha(tok), expires_at=utcnow() + PasswordReset.lifetime())); db.session.commit()
                if current_app.config["SHOW_RESET_LINK"]:
                    flash(("Development mode – no email service is set up. Reset link: ", url_for("auth.reset", token=tok)), "link")
            flash("If that email has an account, a reset link has been prepared.", "ok")
            return redirect(url_for("auth.forgot"))
    return render_template("forgot.html", errors=errors, form=request.form)

@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    r = PasswordReset.query.filter_by(token_hash=sha(token)).first()
    if not r or r.expires_at < utcnow():
        flash("This reset link is invalid or has expired. Request a new one.", "error"); return redirect(url_for("auth.forgot"))
    errors = {}
    if request.method == "POST":
        pw = request.form.get("password", "")
        if pw_error(pw): errors["password"] = pw_error(pw)
        if pw != request.form.get("confirm", ""): errors["confirm"] = "Passwords do not match."
        if not errors:
            r.user.set_password(pw); AuthSession.query.filter_by(user_id=r.user_id).delete(); db.session.delete(r); db.session.commit()
            flash("Password updated. You can log in now.", "ok"); return redirect(url_for("auth.login"))
    return render_template("reset.html", errors=errors, form=request.form)
