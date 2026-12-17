"""Photography session booking creation, confirmation, availability, and cancellation routes."""

from datetime import datetime
from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import Booking, Photographer, db
from services.booking_service import (
    BookingValidationError,
    cancel_customer_booking,
    create_booking,
    get_booked_slots,
    has_booking_conflict,
)

booking_bp = Blueprint("booking", __name__)


@booking_bp.route("/book", methods=["GET", "POST"])
@booking_bp.route("/book/<int:photographer_id>", methods=["GET", "POST"])
@login_required
def book_session(photographer_id: int | None = None):
    """Display and process the photography session booking form."""
    photographers = Photographer.query.order_by(Photographer.name.asc()).all()
    categories = current_app.config["PHOTOGRAPHY_CATEGORIES"]
    time_slots = current_app.config["BOOKING_TIME_SLOTS"]

    selected_photographer_id = photographer_id or request.args.get("photographer_id", type=int)
    selected_photographer = (
        db.session.get(Photographer, selected_photographer_id) if selected_photographer_id else None
    )

    if request.method == "POST":
        form_photographer_id = request.form.get("photographer_id", type=int)
        customer_name = request.form.get("customer_name", "").strip()
        customer_email = request.form.get("customer_email", "").strip()
        customer_phone = request.form.get("customer_phone", "").strip()
        category = request.form.get("category", "").strip()
        event_date = request.form.get("event_date", "").strip()
        event_time = request.form.get("event_time", "").strip() or time_slots[1]
        event_location = request.form.get("event_location", "").strip()
        description = request.form.get("description", "").strip()
        additional_requirements = request.form.get("additional_requirements", "").strip()

        form_data = {
            "photographer_id": form_photographer_id,
            "customer_name": customer_name,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "category": category,
            "event_date": event_date,
            "event_time": event_time,
            "event_location": event_location,
            "description": description,
            "additional_requirements": additional_requirements,
        }

        if not form_photographer_id:
            flash("Please select a photographer.", "danger")
            return render_template(
                "booking.html",
                photographers=photographers,
                categories=categories,
                time_slots=time_slots,
                selected_photographer=selected_photographer,
                form_data=form_data,
            )

        try:
            booking = create_booking(
                user_id=current_user.id,
                photographer_id=form_photographer_id,
                customer_name=customer_name,
                customer_email=customer_email,
                customer_phone=customer_phone,
                category=category,
                event_date_str=event_date,
                event_time=event_time,
                event_location=event_location,
                description=description,
                additional_requirements=additional_requirements,
            )
        except BookingValidationError as exc:
            flash(str(exc), "danger")
            return render_template(
                "booking.html",
                photographers=photographers,
                categories=categories,
                time_slots=time_slots,
                selected_photographer=db.session.get(Photographer, form_photographer_id),
                form_data=form_data,
            )

        flash("Your photography session request has been submitted!", "success")
        return redirect(
            url_for("booking.booking_success", booking_reference=booking.booking_reference)
        )

    default_category = categories[0]
    if selected_photographer:
        spec_lower = selected_photographer.specialization.lower()
        matched_cat = next(
            (c for c in categories if c.lower() == spec_lower or c.split()[0].lower() in spec_lower),
            None,
        )
        if matched_cat:
            default_category = matched_cat

    default_data = {
        "photographer_id": selected_photographer.id if selected_photographer else "",
        "customer_name": current_user.name,
        "customer_email": current_user.email,
        "customer_phone": current_user.phone,
        "category": default_category,
        "event_date": "",
        "event_time": time_slots[1],
        "event_location": "",
        "description": "",
        "additional_requirements": "",
    }
    return render_template(
        "booking.html",
        photographers=photographers,
        categories=categories,
        time_slots=time_slots,
        selected_photographer=selected_photographer,
        form_data=default_data,
    )


@booking_bp.route("/booking/success/<string:booking_reference>")
@login_required
def booking_success(booking_reference: str):
    """Show confirmation details and unique reference for a completed booking."""
    booking = Booking.query.filter_by(booking_reference=booking_reference).first_or_404()
    if booking.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    return render_template("booking_success.html", booking=booking)


@booking_bp.route("/booking/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id: int):
    """Cancel an eligible pending booking for the logged-in customer."""
    booking = db.get_or_404(Booking, booking_id)
    try:
        cancel_customer_booking(booking, current_user.id)
        flash(f"Booking {booking.booking_reference} has been cancelled.", "info")
    except BookingValidationError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("auth.my_bookings"))


@booking_bp.route("/api/photographers/<int:photographer_id>/availability")
@login_required
def check_availability(photographer_id: int):
    """JSON endpoint to check if a photographer is available on a given YYYY-MM-DD date and optional time."""
    date_str = request.args.get("date", "").strip()
    time_str = request.args.get("time", "").strip() or None
    if not date_str:
        return jsonify({"available": False, "message": "No date specified."}), 400

    try:
        target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"available": False, "message": "Invalid date format."}), 400

    booked_slots = get_booked_slots(photographer_id, target_date)
    conflict = has_booking_conflict(photographer_id, target_date, time_str)
    if conflict:
        msg = (
            f"Photographer is already booked on this date for {time_str}."
            if time_str
            else "Photographer already has a booking on this date."
        )
        return jsonify({
            "available": False,
            "message": msg,
            "booked_slots": booked_slots,
        })
    return jsonify({
        "available": True,
        "message": "Date and time slot are available for booking.",
        "booked_slots": booked_slots,
    })
