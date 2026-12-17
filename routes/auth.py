"""Authentication and customer account/dashboard routes."""

import re
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import Booking, User, db
from routes import is_safe_redirect_url
from services.booking_service import get_customer_booking_stats

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new customer account with validation and password hashing."""
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("auth.customer_dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_data = {"name": name, "email": email, "phone": phone}
        errors = []

        if len(name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not EMAIL_REGEX.match(email):
            errors.append("Please provide a valid email address.")
        if len(phone) < 7:
            errors.append("Please provide a valid phone number.")
        if len(password) < 8:
            errors.append("Password must be at least 8 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with that email address already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("register.html", form_data=form_data)

        user = User(name=name, email=email, phone=phone, role="customer")
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash(f"Welcome to CaptureMoments, {user.name}!", "success")
        return redirect(url_for("auth.customer_dashboard"))

    return render_template("register.html", form_data={})


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate an existing customer or administrator."""
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("auth.customer_dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email address or password.", "danger")
            return render_template("login.html", email=email)

        if not user.is_active:
            flash("This account has been deactivated. Please contact support.", "warning")
            return render_template("login.html", email=email)

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.name}.", "success")

        next_url = request.args.get("next")
        if is_safe_redirect_url(next_url):
            return redirect(next_url)

        if user.is_admin:
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("auth.customer_dashboard"))

    return render_template("login.html", email="")


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    """Log out the currently authenticated user."""
    logout_user()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/customer/dashboard")
@login_required
def customer_dashboard():
    """Display the customer's dashboard summary and recent bookings."""
    if current_user.is_admin:
        return redirect(url_for("admin.dashboard"))

    stats = get_customer_booking_stats(current_user.id)
    recent_bookings = (
        Booking.query.filter_by(user_id=current_user.id)
        .order_by(Booking.created_at.desc())
        .limit(5)
        .all()
    )
    return render_template(
        "customer/dashboard.html",
        stats=stats,
        recent_bookings=recent_bookings,
    )


@auth_bp.route("/customer/bookings")
@login_required
def my_bookings():
    """Display the customer's full booking history with status filters."""
    status_filter = request.args.get("status", "all").strip()
    query = Booking.query.filter_by(user_id=current_user.id)
    if status_filter != "all":
        query = query.filter_by(status=status_filter)

    bookings = query.order_by(Booking.event_date.desc(), Booking.created_at.desc()).all()
    stats = get_customer_booking_stats(current_user.id)
    return render_template(
        "customer/my_bookings.html",
        bookings=bookings,
        stats=stats,
        status_filter=status_filter,
    )


@auth_bp.route("/customer/profile", methods=["GET", "POST"])
@login_required
def customer_profile():
    """View and update customer profile details and password."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(name) < 2:
            flash("Name must be at least 2 characters.", "danger")
            return render_template("customer/profile.html")

        if len(phone) < 7:
            flash("Please provide a valid phone number.", "danger")
            return render_template("customer/profile.html")

        if new_password:
            if not current_user.check_password(current_password):
                flash("Current password is incorrect.", "danger")
                return render_template("customer/profile.html")
            if len(new_password) < 8:
                flash("New password must be at least 8 characters.", "danger")
                return render_template("customer/profile.html")
            if new_password != confirm_password:
                flash("New passwords do not match.", "danger")
                return render_template("customer/profile.html")
            current_user.set_password(new_password)

        current_user.name = name
        current_user.phone = phone
        db.session.commit()
        flash("Your profile has been updated.", "success")
        return redirect(url_for("auth.customer_profile"))

    stats = get_customer_booking_stats(current_user.id)
    return render_template("customer/profile.html", stats=stats)
