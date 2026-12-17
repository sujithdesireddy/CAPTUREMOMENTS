"""Public pages, photographer directory, details, reviews, and contact routes."""

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import ContactMessage, Photographer, Review, db
from services.photographer_service import (
    add_review,
    get_distinct_locations,
    get_featured_photographers,
    list_photographers,
)

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Render the CaptureMoments homepage."""
    featured_photographers = get_featured_photographers(limit=6)
    testimonials = (
        Review.query.order_by(Review.rating.desc(), Review.created_at.desc()).limit(3).all()
    )
    categories = current_app.config["PHOTOGRAPHY_CATEGORIES"]
    return render_template(
        "index.html",
        featured_photographers=featured_photographers,
        testimonials=testimonials,
        categories=categories,
    )


@main_bp.route("/photographers")
def photographers():
    """List photographers with search, category, location, and sorting filters."""
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "all").strip()
    location = request.args.get("location", "all").strip()
    sort = request.args.get("sort", "featured").strip()

    results = list_photographers(
        search=search or None,
        category=category if category != "all" else None,
        location=location if location != "all" else None,
        sort=sort,
    )
    categories = current_app.config["PHOTOGRAPHY_CATEGORIES"]
    locations = get_distinct_locations()

    return render_template(
        "photographers.html",
        photographers=results,
        categories=categories,
        locations=locations,
        filters={
            "search": search,
            "category": category,
            "location": location,
            "sort": sort,
        },
    )


@main_bp.route("/photographers/<int:photographer_id>")
def photographer_details(photographer_id: int):
    """Display full photographer profile, portfolio gallery, and customer reviews."""
    photographer = db.get_or_404(Photographer, photographer_id)
    reviews = photographer.reviews.all()
    return render_template(
        "photographer_details.html",
        photographer=photographer,
        reviews=reviews,
    )


@main_bp.route("/photographers/<int:photographer_id>/review", methods=["POST"])
@login_required
def submit_review(photographer_id: int):
    """Persist a customer review for a photographer."""
    photographer = db.get_or_404(Photographer, photographer_id)
    rating_raw = request.form.get("rating", "").strip()
    comment = request.form.get("comment", "").strip()

    try:
        rating = int(rating_raw)
    except ValueError:
        flash("Please choose a valid star rating between 1 and 5.", "danger")
        return redirect(url_for("main.photographer_details", photographer_id=photographer.id))

    if rating < 1 or rating > 5:
        flash("Rating must be between 1 and 5 stars.", "danger")
        return redirect(url_for("main.photographer_details", photographer_id=photographer.id))

    if len(comment) < 8:
        flash("Please write at least a brief review (8+ characters).", "danger")
        return redirect(url_for("main.photographer_details", photographer_id=photographer.id))

    add_review(current_user.id, photographer, rating, comment)
    flash("Thank you! Your review has been published.", "success")
    return redirect(url_for("main.photographer_details", photographer_id=photographer.id))


@main_bp.route("/about")
def about():
    """Render the About CaptureMoments page."""
    stats = {
        "photographers": Photographer.query.count(),
        "reviews": Review.query.count(),
        "categories": len(current_app.config["PHOTOGRAPHY_CATEGORIES"]),
    }
    return render_template("about.html", stats=stats)


@main_bp.route("/contact", methods=["GET", "POST"])
def contact():
    """Render and process the Contact Us inquiry form."""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

        errors = []
        if len(name) < 2:
            errors.append("Please enter your full name.")
        if "@" not in email or "." not in email.split("@")[-1]:
            errors.append("Please enter a valid email address.")
        if len(subject) < 3:
            errors.append("Please enter a subject for your inquiry.")
        if len(message) < 10:
            errors.append("Message must be at least 10 characters long.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "contact.html",
                form_data={"name": name, "email": email, "subject": subject, "message": message},
            )

        inquiry = ContactMessage(
            name=name,
            email=email.lower(),
            subject=subject,
            message=message,
        )
        db.session.add(inquiry)
        db.session.commit()
        flash("Your message has been sent! Our concierge team will respond shortly.", "success")
        return redirect(url_for("main.contact"))

    return render_template("contact.html", form_data={})


@main_bp.route("/health")
def health_check():
    """Lightweight health check endpoint for AWS EC2 / Load Balancer monitoring."""
    return jsonify({"status": "healthy", "service": "CaptureMoments"}), 200
