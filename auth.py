"""
Authentication blueprint — login, signup, logout + email notifications.
"""

import logging
from datetime import datetime, timezone

from flask import (
    Blueprint, render_template, redirect, url_for,
    request, current_app,
)
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

logger = logging.getLogger(__name__)

auth_bp = Blueprint("auth", __name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _now_str() -> str:
    """Human-readable UTC timestamp."""
    return datetime.now(timezone.utc).strftime("%d %B %Y at %I:%M %p UTC")


def _send_emails(user, action: str) -> None:
    """
    Fire-and-forget: sends a notification to the admin and a confirmation to
    the user.  Silently skips if mail is not configured.
    """
    try:
        mail = current_app.extensions.get("mail")
        if not mail:
            return
        if not current_app.config.get("MAIL_USERNAME"):
            return

        from flask_mail import Message

        admin_email = current_app.config.get("ADMIN_EMAIL") or \
                      current_app.config.get("MAIL_USERNAME")
        timestamp   = _now_str()
        action_text = "signed up" if action == "signup" else "logged in"

        # ── Email to admin ──
        admin_msg = Message(
            subject=f"WebScaner — {user.name} has {action_text}",
            sender=current_app.config["MAIL_USERNAME"],
            recipients=[admin_email],
            html=render_template(
                "email_admin.html",
                user=user, action_text=action_text, timestamp=timestamp,
            ),
        )
        mail.send(admin_msg)

        # ── Email to user ──
        user_msg = Message(
            subject="Welcome to WebScaner — You're in!",
            sender=current_app.config["MAIL_USERNAME"],
            recipients=[user.email],
            html=render_template(
                "email_user.html",
                user=user, action_text=action_text, timestamp=timestamp,
            ),
        )
        mail.send(user_msg)

    except Exception as exc:  # noqa: BLE001
        logger.warning("Email send failed: %s", exc)


# ── Routes ────────────────────────────────────────────────────────────────────

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        from models import User
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            remember = bool(request.form.get("remember"))
            login_user(user, remember=remember)
            # Update last-login timestamp
            from extensions import db
            user.last_login = datetime.now(timezone.utc)
            db.session.commit()
            _send_emails(user, "login")
            return redirect(request.args.get("next") or url_for("index"))
        error = "Incorrect email or password — please try again."

    return render_template("login.html", error=error)


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    error = None
    if request.method == "POST":
        from models import User
        from extensions import db

        name     = request.form.get("name", "").strip()
        email    = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            error = "Please fill in all fields."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif User.query.filter_by(email=email).first():
            error = "That email is already registered — try logging in."
        else:
            user = User(
                name=name,
                email=email,
                password_hash=generate_password_hash(password),
            )
            db.session.add(user)
            db.session.commit()
            login_user(user, remember=True)
            _send_emails(user, "signup")
            return redirect(url_for("index"))

    return render_template("signup.html", error=error)


@auth_bp.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("index"))
