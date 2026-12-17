"""Protected administrator routes for managing bookings, photographers, and users."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user

from models import Booking, ContactMessage, Photographer, User, db
from routes import admin_required
from services.booking_service import BookingValidationError, update_booking_status
from services.photographer_service import (
    create_photographer,
    delete_photographer,
    update_photographer,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    """Render the administrator analytics and overview dashboard."""
    total_users = User.query.filter_by(role="customer").count()
    total_photographers = Photographer.query.count()
    total_bookings = Booking.query.count()
    pending_bookings = Booking.query.filter_by(status="Pending").count()
    confirmed_bookings = Booking.query.filter_by(status="Confirmed").count()
    completed_bookings = Booking.query.filter_by(status="Completed").count()
    cancelled_bookings = Booking.query.filter_by(status="Cancelled").count()

    recent_bookings = Booking.query.order_by(Booking.created_at.desc()).limit(8).all()
    recent_messages = ContactMessage.query.order_by(ContactMessage.created_at.desc()).limit(5).all()

    category_stats = []
    for cat in current_app.config["PHOTOGRAPHY_CATEGORIES"]:
        count = Booking.query.filter_by(category=cat).count()
        category_stats.append({"category": cat, "count": count})

    stats = {
        "total_users": total_users,
        "total_photographers": total_photographers,
        "total_bookings": total_bookings,
        "pending_bookings": pending_bookings,
        "confirmed_bookings": confirmed_bookings,
        "completed_bookings": completed_bookings,
        "cancelled_bookings": cancelled_bookings,
    }

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_bookings=recent_bookings,
        recent_messages=recent_messages,
        category_stats=category_stats,
    )


@admin_bp.route("/bookings")
@admin_required
def bookings():
    """View and filter all platform bookings."""
    status_filter = request.args.get("status", "all").strip()
    query = Booking.query
    if status_filter != "all":
        query = query.filter_by(status=status_filter)

    all_bookings = query.order_by(Booking.created_at.desc()).all()
    return render_template(
        "admin/bookings.html",
        bookings=all_bookings,
        status_filter=status_filter,
        statuses=current_app.config["BOOKING_STATUSES"],
    )


@admin_bp.route("/bookings/<int:booking_id>/status", methods=["POST"])
@admin_required
def change_booking_status(booking_id: int):
    """Update the status of a booking (Confirm, Complete, Cancel)."""
    booking = db.get_or_404(Booking, booking_id)
    new_status = request.form.get("status", "").strip()
    try:
        update_booking_status(booking, new_status)
        flash(f"Booking {booking.booking_reference} marked as {new_status}.", "success")
    except BookingValidationError as exc:
        flash(str(exc), "danger")
    return redirect(request.referrer or url_for("admin.bookings"))


@admin_bp.route("/photographers", methods=["GET", "POST"])
@admin_required
def photographers():
    """List photographers and allow administrators to add new photographers."""
    categories = current_app.config["PHOTOGRAPHY_CATEGORIES"]

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        specialization = request.form.get("specialization", "").strip()
        location = request.form.get("location", "").strip()
        experience = request.form.get("experience", type=int, default=1)
        price = request.form.get("price", type=float, default=15000.0)
        description = request.form.get("description", "").strip()
        profile_image = request.form.get("profile_image", "").strip()
        is_featured = bool(request.form.get("is_featured"))
        image_file = request.files.get("image_file")

        if not name or not specialization or not location or not description:
            flash("Please complete all required photographer fields.", "danger")
            return redirect(url_for("admin.photographers"))

        try:
            create_photographer(
                name=name,
                specialization=specialization,
                location=location,
                experience=experience,
                price=price,
                description=description,
                profile_image=profile_image or None,
                image_file=image_file,
                is_featured=is_featured,
            )
            flash(f"Photographer {name} has been added.", "success")
        except ValueError as exc:
            flash(str(exc), "danger")
        return redirect(url_for("admin.photographers"))

    all_photographers = Photographer.query.order_by(Photographer.created_at.desc()).all()
    return render_template(
        "admin/photographers.html",
        photographers=all_photographers,
        categories=categories,
    )


@admin_bp.route("/photographers/<int:photographer_id>/edit", methods=["POST"])
@admin_required
def edit_photographer(photographer_id: int):
    """Update an existing photographer's profile."""
    photographer = db.get_or_404(Photographer, photographer_id)
    name = request.form.get("name", "").strip()
    specialization = request.form.get("specialization", "").strip()
    location = request.form.get("location", "").strip()
    experience = request.form.get("experience", type=int, default=photographer.experience)
    price = request.form.get("price", type=float, default=photographer.price)
    description = request.form.get("description", "").strip()
    profile_image = request.form.get("profile_image", "").strip()
    is_featured = bool(request.form.get("is_featured"))
    image_file = request.files.get("image_file")

    if not name or not specialization or not location or not description:
        flash("All required fields must be filled to update photographer.", "danger")
        return redirect(url_for("admin.photographers"))

    try:
        update_photographer(
            photographer,
            name=name,
            specialization=specialization,
            location=location,
            experience=experience,
            price=price,
            description=description,
            profile_image=profile_image or None,
            image_file=image_file,
            is_featured=is_featured,
        )
        flash(f"Updated profile for {photographer.name}.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")

    return redirect(url_for("admin.photographers"))


@admin_bp.route("/photographers/<int:photographer_id>/delete", methods=["POST"])
@admin_required
def remove_photographer(photographer_id: int):
    """Delete a photographer from the platform."""
    photographer = db.get_or_404(Photographer, photographer_id)
    name = photographer.name
    delete_photographer(photographer)
    flash(f"Photographer {name} has been removed.", "info")
    return redirect(url_for("admin.photographers"))


@admin_bp.route("/users")
@admin_required
def users():
    """List registered users and allow status/role management."""
    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users)


@admin_bp.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_user_status(user_id: int):
    """Activate or deactivate a customer account."""
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("You cannot deactivate your own administrator account.", "warning")
        return redirect(url_for("admin.users"))

    user.is_active_account = not user.is_active_account
    db.session.commit()
    state = "activated" if user.is_active_account else "deactivated"
    flash(f"User {user.email} has been {state}.", "info")
    return redirect(url_for("admin.users"))
