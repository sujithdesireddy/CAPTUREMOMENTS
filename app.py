"""Flask application factory and CLI initialization for CaptureMoments."""

import os
from datetime import datetime
import click
from flask import Flask, render_template
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

from config import config_by_name
from models import User, db
from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.booking import booking_bp
from routes.main import main_bp
from services.photographer_service import init_admin_from_env, seed_sample_photographers

login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Reload the active user object from the session user ID."""
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


def _ensure_sqlite_columns() -> None:
    """Safely add newly added model columns to an existing local SQLite database."""
    engine = db.engine
    if not engine.url.drivername.startswith("sqlite"):
        return

    with engine.begin() as conn:
        for table_name, required_cols in {
            "photographers": {
                "phone": "VARCHAR(40) DEFAULT ''",
                "email": "VARCHAR(180) DEFAULT ''",
                "review_count": "INTEGER NOT NULL DEFAULT 0",
                "availability_info": "VARCHAR(255) DEFAULT 'Available for upcoming dates. Typical confirmation within 24 hours.'",
            },
            "bookings": {
                "event_time": "VARCHAR(30) NOT NULL DEFAULT '10:00 AM'",
            },
        }.items():
            existing = {
                row[1]
                for row in conn.exec_driver_sql(f"PRAGMA table_info({table_name})").fetchall()
            }
            for col_name, col_def in required_cols.items():
                if col_name not in existing:
                    conn.exec_driver_sql(
                        f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def}"
                    )


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the CaptureMoments Flask application."""
    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    cfg = config_by_name.get(env_name, config_by_name["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(cfg)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    csrf.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to access this page."
    login_manager.login_message_category = "info"

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(booking_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_globals():
        return {
            "current_year": datetime.now().year,
            "all_categories": app.config["PHOTOGRAPHY_CATEGORIES"],
        }

    @app.template_filter("inr")
    def format_inr(value) -> str:
        """Format a numeric amount in Indian Rupees with Indian digit grouping."""
        try:
            amount = int(round(float(value)))
        except (TypeError, ValueError):
            return "₹0"
        negative = amount < 0
        digits = str(abs(amount))
        if len(digits) <= 3:
            grouped = digits
        else:
            last_three = digits[-3:]
            rest = digits[:-3]
            parts = []
            while len(rest) > 2:
                parts.append(rest[-2:])
                rest = rest[:-2]
            if rest:
                parts.append(rest)
            grouped = ",".join(reversed(parts)) + "," + last_three
        return f"{'-' if negative else ''}₹{grouped}"

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("404.html", error_code=403, error_title="Access Restricted", error_message="You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html", error_code=404, error_title="Page Not Found", error_message="The page or portfolio you are looking for could not be found."), 404

    @app.errorhandler(500)
    def internal_server_error(error):
        db.session.rollback()
        return render_template("500.html"), 500

    @app.cli.command("init-db")
    def init_db_command():
        """Create database tables and insert sample photographers idempotently."""
        db.create_all()
        inserted = seed_sample_photographers()
        admin_user = init_admin_from_env()
        click.echo(f"Database initialized. Sample photographers inserted: {inserted}.")
        if admin_user:
            click.echo(f"Administrator ready: {admin_user.email}")

    @app.cli.command("init-admin")
    def init_admin_command():
        """Securely create or promote an administrator using env vars or interactive prompt."""
        db.create_all()
        admin_user = init_admin_from_env()
        if admin_user:
            click.echo(f"Administrator initialized from environment: {admin_user.email}")
            return

        name = click.prompt("Administrator Full Name", default="Platform Administrator")
        email = click.prompt("Administrator Email").strip().lower()
        phone = click.prompt("Administrator Phone", default="+1 555-000-0100")
        password = click.prompt(
            "Administrator Password (min 8 chars)",
            hide_input=True,
            confirmation_prompt=True,
        )

        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters long.")

        user = User.query.filter_by(email=email).first()
        if user:
            user.name = name.strip()
            user.phone = phone.strip()
            user.role = "admin"
            user.set_password(password)
        else:
            user = User(name=name.strip(), email=email, phone=phone.strip(), role="admin")
            user.set_password(password)
            db.session.add(user)

        db.session.commit()
        click.echo(f"Administrator account saved securely for {email}.")

    with app.app_context():
        db.create_all()
        _ensure_sqlite_columns()
        if not app.config.get("TESTING"):
            seed_sample_photographers()
            init_admin_from_env()

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=app.config.get("DEBUG", False))
