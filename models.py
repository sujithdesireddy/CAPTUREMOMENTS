"""SQLAlchemy database models for CaptureMoments."""

from datetime import datetime, timezone
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def utc_now() -> datetime:
    """Return timezone-naive UTC datetime compatible with SQLite and PostgreSQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    """Platform user account (customer or administrator)."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="customer", index=True)
    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    bookings = db.relationship(
        "Booking",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    reviews = db.relationship(
        "Review",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )

    def set_password(self, password: str) -> None:
        """Hash and store the user's password securely."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_active(self) -> bool:
        return self.is_active_account

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Photographer(db.Model):
    """Professional photographer profile listed on the platform."""

    __tablename__ = "photographers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    specialization = db.Column(db.String(100), nullable=False, index=True)
    location = db.Column(db.String(120), nullable=False, index=True)
    experience = db.Column(db.Integer, nullable=False, default=1)
    price = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=False)
    profile_image = db.Column(db.String(300), nullable=False)
    portfolio_gallery = db.Column(db.Text, nullable=True, default="")
    phone = db.Column(db.String(40), nullable=True, default="")
    email = db.Column(db.String(180), nullable=True, default="")
    rating = db.Column(db.Float, nullable=False, default=5.0)
    review_count = db.Column(db.Integer, nullable=False, default=0)
    availability_info = db.Column(
        db.String(255),
        nullable=True,
        default="Available for upcoming dates. Typical confirmation within 24 hours.",
    )
    is_featured = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    bookings = db.relationship(
        "Booking",
        back_populates="photographer",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )
    reviews = db.relationship(
        "Review",
        back_populates="photographer",
        cascade="all, delete-orphan",
        order_by="Review.created_at.desc()",
        lazy="dynamic",
    )

    @property
    def gallery_images(self) -> list[str]:
        """Return list of portfolio image paths for this photographer."""
        if not self.portfolio_gallery:
            return [self.profile_image] if self.profile_image else []
        items = [img.strip() for img in self.portfolio_gallery.split(",") if img.strip()]
        return items or ([self.profile_image] if self.profile_image else [])

    @property
    def total_reviews(self) -> int:
        """Return total review count combining baseline and persisted reviews."""
        persisted = self.reviews.count()
        return max(self.review_count or 0, persisted)

    @property
    def has_valid_contact(self) -> bool:
        """Return True when demonstration phone or email contact details are present."""
        return bool((self.phone and self.phone.strip()) or (self.email and "@" in self.email))

    def recalculate_rating(self, new_rating: int | None = None) -> float:
        """Recalculate average rating from persisted reviews and baseline count."""
        all_reviews = self.reviews.all()
        if new_rating is not None and (self.review_count or 0) > len(all_reviews) - 1:
            prior_count = max(0, (self.review_count or 0))
            self.rating = round(((self.rating * prior_count) + new_rating) / (prior_count + 1), 1)
            self.review_count = prior_count + 1
            return self.rating
        if not all_reviews:
            return self.rating
        avg = sum(r.rating for r in all_reviews) / len(all_reviews)
        self.rating = round(avg, 1)
        self.review_count = max(self.review_count or 0, len(all_reviews))
        return self.rating

    def __repr__(self) -> str:
        return f"<Photographer {self.name} ({self.specialization})>"


class Booking(db.Model):
    """Photography session booking record."""

    __tablename__ = "bookings"

    id = db.Column(db.Integer, primary_key=True)
    booking_reference = db.Column(db.String(32), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    photographer_id = db.Column(
        db.Integer, db.ForeignKey("photographers.id"), nullable=False, index=True
    )
    customer_name = db.Column(db.String(120), nullable=False)
    customer_email = db.Column(db.String(180), nullable=False)
    customer_phone = db.Column(db.String(30), nullable=False)
    category = db.Column(db.String(100), nullable=False)
    event_date = db.Column(db.Date, nullable=False, index=True)
    event_time = db.Column(db.String(30), nullable=False, default="10:00 AM")
    event_location = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    additional_requirements = db.Column(db.Text, nullable=True, default="")
    status = db.Column(db.String(20), nullable=False, default="Pending", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="bookings")
    photographer = db.relationship("Photographer", back_populates="bookings")

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('Pending', 'Confirmed', 'Completed', 'Cancelled')",
            name="ck_booking_status",
        ),
    )

    def __repr__(self) -> str:
        return f"<Booking {self.booking_reference} ({self.status})>"


class Review(db.Model):
    """Customer review and rating for a photographer."""

    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    photographer_id = db.Column(
        db.Integer, db.ForeignKey("photographers.id"), nullable=False, index=True
    )
    rating = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="reviews")
    photographer = db.relationship("Photographer", back_populates="reviews")

    __table_args__ = (
        db.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_review_rating_range"),
    )

    def __repr__(self) -> str:
        return f"<Review {self.rating}/5 for photographer {self.photographer_id}>"


class ContactMessage(db.Model):
    """Contact inquiry submitted via the public Contact page."""

    __tablename__ = "contact_messages"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), nullable=False)
    subject = db.Column(db.String(180), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    def __repr__(self) -> str:
        return f"<ContactMessage {self.email}: {self.subject}>"
