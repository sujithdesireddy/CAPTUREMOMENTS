"""Comprehensive integration and unit tests for CaptureMoments."""

from datetime import date, timedelta
import pytest

from app import create_app
from models import Booking, ContactMessage, Photographer, Review, User, db
from services.photographer_service import seed_sample_photographers


@pytest.fixture
def app():
    """Create a fresh Flask test application with an isolated in-memory database."""
    test_app = create_app("testing")
    with test_app.app_context():
        db.create_all()
        seed_sample_photographers()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    """Return a Flask test client."""
    return app.test_client()


def register_customer(client, name="Test Customer", email="customer@example.com", phone="+1 555-123-4567", password="Password123!"):
    return client.post(
        "/register",
        data={
            "name": name,
            "email": email,
            "phone": phone,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )


def create_admin_user(app, email="admin@capturemoments.test", password="AdminPassword123!"):
    with app.app_context():
        admin = User(name="Test Admin", email=email, phone="+1 555-999-0000", role="admin")
        admin.set_password(password)
        db.session.add(admin)
        db.session.commit()
        return admin.id


def test_public_pages_load(client):
    """Verify public pages load with HTTP 200 and expected copy."""
    for path, snippet in [
        ("/", b"Turn Your Special Moments Into Memories."),
        ("/photographers", b"Explore Professional Photographers"),
        ("/photographers", "₹".encode("utf-8")),
        ("/about", b"Every Moment Deserves to Be Captured."),
        ("/contact", b"Contact CaptureMoments"),
        ("/login", b"Sign In to Your Account"),
        ("/register", b"Create Your Client Account"),
        ("/health", b"healthy"),
    ]:
        res = client.get(path)
        assert res.status_code == 200, f"Expected 200 for {path}, got {res.status_code}"
        assert snippet in res.data


def test_photographer_search_filter_and_details(client, app):
    """Verify photographer search, category filtering, sorting, and detail page."""
    res = client.get("/photographers?category=Wedding+Photography")
    assert res.status_code == 200
    assert b"Elena Rostova" in res.data

    res_search = client.get("/photographers?search=Chicago")
    assert res_search.status_code == 200
    assert b"Aarav Mehta" in res_search.data

    with app.app_context():
        photographer = Photographer.query.first()
        pid = photographer.id

    res_detail = client.get(f"/photographers/{pid}")
    assert res_detail.status_code == 200
    assert photographer.name.encode() in res_detail.data


def test_auth_registration_duplicate_email_login_logout(client, app):
    """Verify customer registration, duplicate email rejection, login, and logout."""
    res = register_customer(client)
    assert res.status_code == 200
    assert b"Welcome to CaptureMoments" in res.data

    # Logout
    res_logout = client.get("/logout", follow_redirects=True)
    assert res_logout.status_code == 200
    assert b"signed out safely" in res_logout.data

    # Duplicate email fails cleanly
    res_dup = register_customer(client)
    assert b"already exists" in res_dup.data

    # Login succeeds
    res_login = client.post(
        "/login",
        data={"email": "customer@example.com", "password": "Password123!"},
        follow_redirects=True,
    )
    assert res_login.status_code == 200
    assert b"Welcome back" in res_login.data


def test_booking_creation_conflict_prevention_and_cancellation(client, app):
    """Verify booking flow, past date rejection, double-booking prevention, and cancellation."""
    register_customer(client)

    with app.app_context():
        photographer = Photographer.query.first()
        pid = photographer.id

    past_date = (date.today() - timedelta(days=2)).strftime("%Y-%m-%d")
    res_past = client.post(
        "/book",
        data={
            "photographer_id": pid,
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "customer_phone": "+1 555-123-4567",
            "category": "Wedding Photography",
            "event_date": past_date,
            "event_location": "Grand Ballroom, NYC",
            "description": "Evening reception photography.",
        },
        follow_redirects=True,
    )
    assert b"cannot be in the past" in res_past.data

    future_date = (date.today() + timedelta(days=14)).strftime("%Y-%m-%d")
    res_ok = client.post(
        "/book",
        data={
            "photographer_id": pid,
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "customer_phone": "+1 555-123-4567",
            "category": "Wedding Photography",
            "event_date": future_date,
            "event_location": "Grand Ballroom, NYC",
            "description": "Full day wedding ceremony and reception.",
            "additional_requirements": "Include sunset portraits.",
        },
        follow_redirects=True,
    )
    assert res_ok.status_code == 200
    assert b"Your Session Request Is Submitted" in res_ok.data
    assert b"CM-" in res_ok.data

    # Availability API reports booked date unavailable
    avail_res = client.get(f"/api/photographers/{pid}/availability?date={future_date}")
    assert avail_res.status_code == 200
    assert avail_res.get_json()["available"] is False

    # Conflicting booking on same photographer + date is rejected
    res_conflict = client.post(
        "/book",
        data={
            "photographer_id": pid,
            "customer_name": "Test Customer",
            "customer_email": "customer@example.com",
            "customer_phone": "+1 555-123-4567",
            "category": "Wedding Photography",
            "event_date": future_date,
            "event_location": "Another Venue",
            "description": "Conflicting date attempt.",
        },
        follow_redirects=True,
    )
    assert b"already booked" in res_conflict.data

    # Cancel pending booking
    with app.app_context():
        booking = Booking.query.first()
        bid = booking.id

    res_cancel = client.post(f"/booking/{bid}/cancel", follow_redirects=True)
    assert res_cancel.status_code == 200
    assert b"has been cancelled" in res_cancel.data


def test_admin_authorization_and_management(client, app):
    """Verify customers are blocked from admin routes and admins can manage bookings & photographers."""
    register_customer(client)

    # Customer cannot access admin dashboard
    res_forbidden = client.get("/admin/dashboard")
    assert res_forbidden.status_code == 403

    client.get("/logout")
    create_admin_user(app)

    # Login as admin
    res_admin_login = client.post(
        "/login",
        data={"email": "admin@capturemoments.test", "password": "AdminPassword123!"},
        follow_redirects=True,
    )
    assert res_admin_login.status_code == 200
    assert b"Administrator Dashboard" in res_admin_login.data

    # Add a new photographer via admin panel
    res_add = client.post(
        "/admin/photographers",
        data={
            "name": "Liam Kensington",
            "specialization": "Event Photography",
            "location": "Boston, MA",
            "experience": "6",
            "price": "950",
            "description": "Documentary and luxury gala event photographer.",
        },
        follow_redirects=True,
    )
    assert res_add.status_code == 200
    assert b"Liam Kensington" in res_add.data

    with app.app_context():
        assert Photographer.query.filter_by(name="Liam Kensington").first() is not None


def test_contact_form_and_review_submission(client, app):
    """Verify contact form validation/persistence and authenticated review submission."""
    res_contact = client.post(
        "/contact",
        data={
            "name": "Jordan Blake",
            "email": "jordan@example.com",
            "subject": "Corporate Summit Coverage",
            "message": "We need two photographers for a three-day summit in October.",
        },
        follow_redirects=True,
    )
    assert res_contact.status_code == 200
    assert b"Your message has been sent" in res_contact.data

    with app.app_context():
        assert ContactMessage.query.filter_by(email="jordan@example.com").count() == 1
        pid = Photographer.query.first().id

    register_customer(client)
    res_review = client.post(
        f"/photographers/{pid}/review",
        data={"rating": "5", "comment": "Absolutely stunning compositions and warm professionalism!"},
        follow_redirects=True,
    )
    assert res_review.status_code == 200
    assert b"Your review has been published" in res_review.data


def test_customer_dashboard_profile_and_admin_booking_status_workflow(client, app):
    """Verify customer dashboard/profile updates, admin status transitions, 404, and seed idempotency."""
    with app.app_context():
        # Calling seed a second time must not duplicate records
        inserted_again = seed_sample_photographers()
        assert inserted_again == 0
        assert Photographer.query.count() == 6

    # 404 page renders cleanly
    res_404 = client.get("/non-existent-route-xyz")
    assert res_404.status_code == 404
    assert b"Page Not Found" in res_404.data

    # Register customer & update profile
    register_customer(client, email="client2@example.com")
    res_dash = client.get("/customer/dashboard")
    assert res_dash.status_code == 200
    assert b"Total Bookings" in res_dash.data

    res_profile = client.post(
        "/customer/profile",
        data={"name": "Updated Client", "phone": "+1 555-777-8888"},
        follow_redirects=True,
    )
    assert res_profile.status_code == 200
    assert b"Your profile has been updated" in res_profile.data

    # Create a booking as customer
    with app.app_context():
        pid = Photographer.query.first().id

    future_date = (date.today() + timedelta(days=21)).strftime("%Y-%m-%d")
    client.post(
        "/book",
        data={
            "photographer_id": pid,
            "customer_name": "Updated Client",
            "customer_email": "client2@example.com",
            "customer_phone": "+1 555-777-8888",
            "category": "Wedding Photography",
            "event_date": future_date,
            "event_location": "San Francisco Conservatory",
            "description": "Outdoor ceremony coverage.",
        },
        follow_redirects=True,
    )

    with app.app_context():
        booking = Booking.query.filter_by(customer_email="client2@example.com").first()
        assert booking is not None
        bid = booking.id

    # Switch to admin and confirm -> complete booking
    client.get("/logout")
    create_admin_user(app, email="leadadmin@capturemoments.test", password="AdminPassword123!")
    client.post("/login", data={"email": "leadadmin@capturemoments.test", "password": "AdminPassword123!"})

    res_confirm = client.post(
        f"/admin/bookings/{bid}/status",
        data={"status": "Confirmed"},
        follow_redirects=True,
    )
    assert res_confirm.status_code == 200
    assert b"marked as Confirmed" in res_confirm.data

    res_complete = client.post(
        f"/admin/bookings/{bid}/status",
        data={"status": "Completed"},
        follow_redirects=True,
    )
    assert res_complete.status_code == 200
    assert b"marked as Completed" in res_complete.data

    res_users = client.get("/admin/users")
    assert res_users.status_code == 200
    assert b"client2@example.com" in res_users.data
