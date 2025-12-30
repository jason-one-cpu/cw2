from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..extensions import db
from ..forms import LoginForm, RegisterForm
from ..models import User
from ..services.audit_log import log_action

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("events.list_events"))

    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data.lower()).first():
            flash("Email already registered.", "danger")
            return render_template("auth/register.html", form=form)

        if User.query.filter_by(username=form.username.data).first():
            flash("Username already taken.", "danger")
            return render_template("auth/register.html", form=form)

        u = User(username=form.username.data, email=form.email.data.lower())
        u.set_password(form.password.data)
        db.session.add(u)
        db.session.commit()

        login_user(u)
        log_action("register_account")
        flash("Account created. Welcome!", "success")
        return redirect(url_for("events.list_events"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("events.list_events"))

    form = LoginForm()
    if form.validate_on_submit():
        u = User.query.filter_by(email=form.email.data.lower()).first()
        if not u or not u.check_password(form.password.data):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", form=form)

        login_user(u)
        log_action("login")
        flash("Logged in successfully.", "success")

        next_url = request.args.get("next")
        return redirect(next_url or url_for("events.list_events"))

    return render_template("auth/login.html", form=form)


@auth_bp.post("/logout")
@login_required
def logout():
    log_action("logout")
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("events.list_events"))
