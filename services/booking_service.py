"""Booking lifecycle service: validation, conflict prevention, creation, and status transitions."""

import uuid
from datetime import date, datetime, timezone
from typing import Optional

from models import Booking, Photographer, db


class BookingValidationError(ValueError):
    """Raised when booking inputs violate business rules."""


def generate_booking_reference() -> str:
    """Generate a unique human-readable booking reference code."""
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    while True:
        suffix = uuid.uuid4().hex[:6].upper()
        ref = f"CM-{date_part}-{suffix}"
        if not Booking.query.filter_by(booking_reference=ref).first():
            return ref


def has_booking_conflict(
    photographer_id: int,
    event_date: date,
    event_time: Optional[str] = None,
    exclude_booking_id: Optional[int] = None,
) -> bool:
    """Check whether a photographer already has an active booking on the requested date/time."""
    query = Booking.query.filter(
        Booking.photographer_id == photographer_id,
        Booking.event_date == event_date,
        Booking.status != "Cancelled",
    )
    if exclude_booking_id is not None:
        query = query.filter(Booking.id != exclude_booking_id)

    active_bookings = query.all()
    if not active_bookings:
        return False

    if not event_time:
        return True

    normalized_time = event_time.strip()
    if normalized_time == "Full Day":
        return True

    return any(
        (b.event_time or "").strip() in {normalized_time, "Full Day"}
        for b in active_bookings
    )


def get_booked_slots(photographer_id: int, event_date: date) -> list[str]:
    """Return active booked time slots for a photographer on a given date."""
    rows = Booking.query.filter(
        Booking.photographer_id == photographer_id,
        Booking.event_date == event_date,
        Booking.status != "Cancelled",
    ).all()
    return [b.event_time for b in rows if b.event_time]


def parse_event_date(date_str: str) -> date:
    """Parse YYYY-MM-DD date string and reject past dates."""
    if not date_str:
        raise BookingValidationError("Please select an event date.")
    try:
        parsed = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise BookingValidationError("Invalid date format. Please use YYYY-MM-DD.") from exc

    if parsed < date.today():
        raise BookingValidationError("Event date cannot be in the past.")
    return parsed


def create_booking(
    *,
    user_id: int,
    photographer_id: int,
    customer_name: str,
    customer_email: str,
    customer_phone: str,
    category: str,
    event_date_str: str,
    event_time: str = "11:00 AM",
    event_location: str,
    description: str,
    additional_requirements: str = "",
) -> Booking:
    """Validate inputs, check photographer availability, and create a new booking."""
    if not customer_name.strip() or not customer_email.strip() or not customer_phone.strip():
        raise BookingValidationError("Customer name, email, and phone number are required.")

    clean_email = customer_email.strip().lower()
    if "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        raise BookingValidationError("Please enter a valid email address.")

    if len(customer_phone.strip()) < 7:
        raise BookingValidationError("Please enter a valid contact phone number.")

    if not category.strip():
        raise BookingValidationError("Please select a photography category.")

    if not event_time or not event_time.strip():
        raise BookingValidationError("Please select an event time.")

    if not event_location.strip() or not description.strip():
        raise BookingValidationError("Event location and description are required.")

    photographer = db.session.get(Photographer, photographer_id)
    if not photographer:
        raise BookingValidationError("Selected photographer was not found.")

    parsed_date = parse_event_date(event_date_str)
    clean_time = event_time.strip()

    if has_booking_conflict(photographer.id, parsed_date, clean_time):
        raise BookingValidationError(
            f"{photographer.name} is already booked on {parsed_date.strftime('%B %d, %Y')} "
            f"for {clean_time}. Please select another date, time slot, or photographer."
        )

    booking = Booking(
        booking_reference=generate_booking_reference(),
        user_id=user_id,
        photographer_id=photographer.id,
        customer_name=customer_name.strip(),
        customer_email=clean_email,
        customer_phone=customer_phone.strip(),
        category=category.strip(),
        event_date=parsed_date,
        event_time=clean_time,
        event_location=event_location.strip(),
        description=description.strip(),
        additional_requirements=(additional_requirements or "").strip(),
        status="Pending",
    )
    db.session.add(booking)
    db.session.commit()
    return booking


def cancel_customer_booking(booking: Booking, user_id: int) -> Booking:
    """Allow a customer to cancel their own pending booking."""
    if booking.user_id != user_id:
        raise BookingValidationError("You are not authorized to cancel this booking.")
    if booking.status != "Pending":
        raise BookingValidationError("Only pending bookings can be cancelled.")

    booking.status = "Cancelled"
    db.session.commit()
    return booking


def update_booking_status(booking: Booking, new_status: str) -> Booking:
    """Update booking status by an administrator."""
    allowed_statuses = {"Pending", "Confirmed", "Completed", "Cancelled"}
    if new_status not in allowed_statuses:
        raise BookingValidationError(f"Unsupported booking status: {new_status}")

    booking.status = new_status
    db.session.commit()
    return booking


def get_customer_booking_stats(user_id: int) -> dict[str, int]:
    """Return booking counts grouped by status for a specific customer."""
    bookings = Booking.query.filter_by(user_id=user_id).all()
    return {
        "total": len(bookings),
        "pending": sum(1 for b in bookings if b.status == "Pending"),
        "confirmed": sum(1 for b in bookings if b.status == "Confirmed"),
        "completed": sum(1 for b in bookings if b.status == "Completed"),
        "cancelled": sum(1 for b in bookings if b.status == "Cancelled"),
    }
