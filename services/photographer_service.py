"""Photographer management, filtering, reviews, and idempotent sample data seeding."""

import os
import uuid
from pathlib import Path
from typing import Optional
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from flask import current_app
from models import Photographer, Review, User, db


def allowed_image_file(filename: str) -> bool:
    """Validate that an uploaded filename has an allowed image extension."""
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    allowed = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    return ext in allowed


def save_uploaded_image(file_storage: Optional[FileStorage], subfolder: str = "uploads") -> Optional[str]:
    """Safely validate and save an uploaded image file, returning its static-relative path."""
    if not file_storage or not file_storage.filename:
        return None

    filename = secure_filename(file_storage.filename)
    if not filename or not allowed_image_file(filename):
        raise ValueError("Invalid image format. Allowed formats: PNG, JPG, JPEG, WEBP.")

    ext = filename.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex[:12]}.{ext}"

    # Storage backend abstraction for future AWS S3 integration
    storage_backend = current_app.config.get("STORAGE_BACKEND", "local")
    if storage_backend == "s3":
        # Placeholder hook for boto3 S3 upload in AWS deployment
        raise NotImplementedError("S3 storage backend requires AWS SDK configuration.")

    upload_root = Path(current_app.config["UPLOAD_FOLDER"])
    upload_root.mkdir(parents=True, exist_ok=True)
    target_path = upload_root / unique_name
    file_storage.save(target_path)

    return f"uploads/{unique_name}"


def list_photographers(
    search: Optional[str] = None,
    category: Optional[str] = None,
    location: Optional[str] = None,
    sort: Optional[str] = None,
) -> list[Photographer]:
    """Query photographers with optional search, category, location, and sorting."""
    query = Photographer.query

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            db.or_(
                Photographer.name.ilike(term),
                Photographer.specialization.ilike(term),
                Photographer.location.ilike(term),
                Photographer.description.ilike(term),
            )
        )

    if category and category.lower() != "all":
        query = query.filter(Photographer.specialization == category.strip())

    if location and location.lower() != "all":
        query = query.filter(Photographer.location == location.strip())

    if sort == "price_asc":
        query = query.order_by(Photographer.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Photographer.price.desc())
    elif sort == "rating":
        query = query.order_by(Photographer.rating.desc(), Photographer.experience.desc())
    elif sort == "experience":
        query = query.order_by(Photographer.experience.desc())
    else:
        query = query.order_by(Photographer.is_featured.desc(), Photographer.rating.desc())

    return query.all()


def get_featured_photographers(limit: int = 6) -> list[Photographer]:
    """Return top featured photographers for the homepage."""
    return (
        Photographer.query.order_by(Photographer.is_featured.desc(), Photographer.rating.desc())
        .limit(limit)
        .all()
    )


def get_distinct_locations() -> list[str]:
    """Return sorted distinct locations across all registered photographers."""
    rows = db.session.query(Photographer.location).distinct().order_by(Photographer.location.asc()).all()
    return [row[0] for row in rows if row[0]]


def create_photographer(
    *,
    name: str,
    specialization: str,
    location: str,
    experience: int,
    price: float,
    description: str,
    profile_image: Optional[str] = None,
    image_file: Optional[FileStorage] = None,
    is_featured: bool = False,
    rating: float = 4.9,
) -> Photographer:
    """Create and persist a new photographer profile."""
    resolved_image = profile_image or "images/photographers/photographer_1.png"
    if image_file and image_file.filename:
        uploaded_path = save_uploaded_image(image_file)
        if uploaded_path:
            resolved_image = uploaded_path

    photographer = Photographer(
        name=name.strip(),
        specialization=specialization.strip(),
        location=location.strip(),
        experience=max(0, int(experience)),
        price=max(0.0, float(price)),
        description=description.strip(),
        profile_image=resolved_image,
        portfolio_gallery=resolved_image,
        rating=min(5.0, max(1.0, float(rating))),
        is_featured=bool(is_featured),
    )
    db.session.add(photographer)
    db.session.commit()
    return photographer


def update_photographer(
    photographer: Photographer,
    *,
    name: str,
    specialization: str,
    location: str,
    experience: int,
    price: float,
    description: str,
    profile_image: Optional[str] = None,
    image_file: Optional[FileStorage] = None,
    is_featured: bool = False,
) -> Photographer:
    """Update an existing photographer profile."""
    photographer.name = name.strip()
    photographer.specialization = specialization.strip()
    photographer.location = location.strip()
    photographer.experience = max(0, int(experience))
    photographer.price = max(0.0, float(price))
    photographer.description = description.strip()
    photographer.is_featured = bool(is_featured)

    if image_file and image_file.filename:
        uploaded_path = save_uploaded_image(image_file)
        if uploaded_path:
            photographer.profile_image = uploaded_path
    elif profile_image:
        photographer.profile_image = profile_image.strip()

    db.session.commit()
    return photographer


def delete_photographer(photographer: Photographer) -> None:
    """Remove a photographer from the database."""
    db.session.delete(photographer)
    db.session.commit()


def add_review(user_id: int, photographer: Photographer, rating: int, comment: str) -> Review:
    """Create a review for a photographer and update their aggregate rating."""
    clean_rating = min(5, max(1, int(rating)))
    review = Review(
        user_id=user_id,
        photographer_id=photographer.id,
        rating=clean_rating,
        comment=comment.strip(),
    )
    db.session.add(review)
    db.session.flush()
    photographer.recalculate_rating()
    db.session.commit()
    return review


def seed_sample_photographers() -> int:
    """Insert initial realistic photographers and sample reviews idempotently."""
    if Photographer.query.count() > 0:
        return 0

    sample_photographers = [
        {
            "name": "Elena Rostova",
            "specialization": "Wedding Photography",
            "location": "New York, NY",
            "experience": 9,
            "price": 85000.0,
            "rating": 4.9,
            "is_featured": True,
            "profile_image": "images/photographers/photographer_1.png",
            "portfolio_gallery": (
                "images/photographers/photographer_1.png,"
                "images/photographers/portfolio_wedding_1.png,"
                "images/photographers/portfolio_wedding_2.png"
            ),
            "description": (
                "Editorial and documentary wedding photographer known for timeless natural-light "
                "storytelling, candid emotional portraits, and refined film-inspired color grading."
            ),
        },
        {
            "name": "Marcus Vance",
            "specialization": "Portrait Photography",
            "location": "Los Angeles, CA",
            "experience": 7,
            "price": 18000.0,
            "rating": 4.8,
            "is_featured": True,
            "profile_image": "images/photographers/photographer_2.png",
            "portfolio_gallery": (
                "images/photographers/photographer_2.png,"
                "images/photographers/portfolio_portrait_1.png,"
                "images/photographers/portfolio_portrait_2.png"
            ),
            "description": (
                "Studio and environmental portrait specialist crafting magazine-quality headshots, "
                "creative personal branding sessions, and expressive fine-art portraiture."
            ),
        },
        {
            "name": "Aarav Mehta",
            "specialization": "Event Photography",
            "location": "Chicago, IL",
            "experience": 8,
            "price": 45000.0,
            "rating": 4.9,
            "is_featured": True,
            "profile_image": "images/photographers/photographer_3.png",
            "portfolio_gallery": (
                "images/photographers/photographer_3.png,"
                "images/photographers/portfolio_event_1.png,"
                "images/photographers/portfolio_event_2.png"
            ),
            "description": (
                "Corporate gala, cultural festival, and luxury milestone event photographer delivering "
                "fast turnaround galleries with crisp low-light coverage and authentic energy."
            ),
        },
        {
            "name": "Sophia Lin",
            "specialization": "Birthday Photography",
            "location": "San Francisco, CA",
            "experience": 6,
            "price": 15000.0,
            "rating": 4.8,
            "is_featured": True,
            "profile_image": "images/photographers/photographer_4.png",
            "portfolio_gallery": (
                "images/photographers/photographer_4.png,"
                "images/photographers/portfolio_birthday_1.png,"
                "images/photographers/portfolio_birthday_2.png"
            ),
            "description": (
                "Warm, joyful lifestyle photographer capturing milestone birthdays, intimate family "
                "gatherings, and vibrant celebration details with effortless grace."
            ),
        },
        {
            "name": "Julian Mercer",
            "specialization": "Wedding Photography",
            "location": "Austin, TX",
            "experience": 11,
            "price": 125000.0,
            "rating": 5.0,
            "is_featured": True,
            "profile_image": "images/photographers/photographer_5.png",
            "portfolio_gallery": (
                "images/photographers/photographer_5.png,"
                "images/photographers/portfolio_wedding_1.png,"
                "images/photographers/portfolio_wedding_2.png"
            ),
            "description": (
                "Destination wedding and elopement artist blending architectural composition with "
                "golden-hour warmth to create heirloom galleries for modern couples."
            ),
        },
        {
            "name": "Camille Laurent",
            "specialization": "Portrait Photography",
            "location": "Miami, FL",
            "experience": 5,
            "price": 24000.0,
            "rating": 4.7,
            "is_featured": True,
            "profile_image": "images/photographers/photographer_6.png",
            "portfolio_gallery": (
                "images/photographers/photographer_6.png,"
                "images/photographers/portfolio_portrait_1.png,"
                "images/photographers/portfolio_portrait_2.png"
            ),
            "description": (
                "Sun-drenched editorial portrait and fashion photographer specializing in coastal "
                "sessions, couple portraits, and luminous luxury storytelling."
            ),
        },
    ]

    created_photographers = []
    for item in sample_photographers:
        photographer = Photographer(**item)
        db.session.add(photographer)
        created_photographers.append(photographer)

    db.session.flush()

    # Seed sample verified customer reviews only if no users exist yet
    if User.query.filter_by(role="customer").count() == 0:
        reviewer_one = User(
            name="Claire Bennett",
            email="claire.bennett@example.com",
            phone="+1 555-234-8910",
            role="customer",
        )
        reviewer_one.set_password(os.urandom(16).hex())

        reviewer_two = User(
            name="Daniel Harper",
            email="daniel.harper@example.com",
            phone="+1 555-876-4321",
            role="customer",
        )
        reviewer_two.set_password(os.urandom(16).hex())

        db.session.add_all([reviewer_one, reviewer_two])
        db.session.flush()

        sample_reviews = [
            (reviewer_one.id, created_photographers[0].id, 5, "Elena captured every candid laugh and tear at our wedding. The gallery feels like a cinema still."),
            (reviewer_two.id, created_photographers[1].id, 5, "Marcus made the entire portrait session effortless. Best executive and creative shots I have ever had."),
            (reviewer_one.id, created_photographers[2].id, 5, "Aarav delivered our corporate summit photos in under 48 hours—stunning framing and lighting."),
            (reviewer_two.id, created_photographers[3].id, 5, "Sophia photographed my daughter's milestone birthday and caught every joyful moment naturally."),
            (reviewer_one.id, created_photographers[4].id, 5, "Julian's eye for light and composition is unmatched. Worth every single penny."),
            (reviewer_two.id, created_photographers[5].id, 5, "Camille gave clear direction and created luminous sunset portraits we will treasure forever."),
        ]
        for uid, pid, rating, comment in sample_reviews:
            db.session.add(Review(user_id=uid, photographer_id=pid, rating=rating, comment=comment))

        db.session.flush()
        for photographer in created_photographers:
            photographer.recalculate_rating()

    db.session.commit()
    return len(created_photographers)


def init_admin_from_env() -> Optional[User]:
    """Create an administrator account securely from environment variables if provided."""
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "").strip()
    admin_name = os.environ.get("ADMIN_NAME", "Platform Administrator").strip()
    admin_phone = os.environ.get("ADMIN_PHONE", "+1 555-000-0100").strip()

    if not admin_email or not admin_password:
        return None

    existing = User.query.filter_by(email=admin_email).first()
    if existing:
        if existing.role != "admin":
            existing.role = "admin"
            db.session.commit()
        return existing

    admin_user = User(
        name=admin_name,
        email=admin_email,
        phone=admin_phone,
        role="admin",
    )
    admin_user.set_password(admin_password)
    db.session.add(admin_user)
    db.session.commit()
    return admin_user
