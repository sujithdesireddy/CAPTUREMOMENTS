# CaptureMoments

**"Every Moment Deserves to Be Captured."**

CaptureMoments is a modern online photography booking platform built with **Python Flask**, **SQLAlchemy**, **Flask-Login**, and **Bootstrap 5**. It connects customers with verified professional photographers across Wedding, Birthday, Event, and Portrait photography, and is architected for seamless deployment to **AWS Cloud (EC2, RDS, S3, CloudWatch)**.

---

## Key Features

### Customer Experience
- **Cinematic Homepage & Category Discovery:** Browse photography specialties, featured artists, transparent pricing, and client testimonials.
- **Photographer Directory & Search:** Filter by keyword, category, and city, and sort by featured, lowest/highest price, rating, or experience.
- **Artist Profiles & Portfolios:** Inspect artist bios, portfolio galleries, starting rates, and published client reviews.
- **Smart Session Booking:** Submit session requests with past-date rejection, live date-availability checking, conflict prevention (no double-booking the same photographer on the same date), and unique booking reference generation (`CM-YYYYMMDD-XXXXXX`).
- **Client Dashboard:** Track booking counts (`Total`, `Pending`, `Confirmed`, `Completed`), view booking history, cancel eligible pending bookings, submit reviews, and update profile/password settings.

### Administrator Portal
- **Role-Based Access Control:** Strictly protected `/admin/*` routes inaccessible to standard customer accounts.
- **Operations Overview:** Real-time metrics for customers, photographers, booking status breakdown, category breakdown, and recent contact inquiries.
- **Booking Lifecycle Management:** Confirm incoming bookings, mark completed sessions, or cancel reservations.
- **Photographer CRUD:** Add, edit, feature, or remove photographers with validated optional local image uploads.
- **User Management:** View registered customers and activate/deactivate accounts.

---

## Technology Stack

- **Backend:** Python 3.13, Flask, Flask Blueprints, Flask-SQLAlchemy, Flask-Login, Flask-WTF (CSRF), Werkzeug
- **Database:** SQLite (local development) with SQLAlchemy ORM ready for Amazon RDS PostgreSQL/MySQL
- **Frontend:** HTML5, CSS3, Bootstrap 5, Font Awesome 6, Vanilla JavaScript
- **Testing:** Pytest

---

## Project Structure

```text
CaptureMoments/
├── app.py
├── config.py
├── models.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── routes/
│   ├── __init__.py
│   ├── main.py
│   ├── auth.py
│   ├── booking.py
│   └── admin.py
├── services/
│   ├── __init__.py
│   ├── photographer_service.py
│   └── booking_service.py
├── instance/
│   └── .gitkeep
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── photographers.html
│   ├── photographer_details.html
│   ├── about.html
│   ├── contact.html
│   ├── login.html
│   ├── register.html
│   ├── booking.html
│   ├── booking_success.html
│   ├── 404.html
│   ├── 500.html
│   ├── customer/
│   │   ├── dashboard.html
│   │   ├── my_bookings.html
│   │   └── profile.html
│   └── admin/
│       ├── dashboard.html
│       ├── bookings.html
│       ├── photographers.html
│       └── users.html
├── static/
│   ├── css/
│   │   ├── style.css
│   │   ├── responsive.css
│   │   └── dashboard.css
│   ├── js/
│   │   ├── main.js
│   │   ├── booking.js
│   │   └── dashboard.js
│   ├── images/
│   │   └── photographers/
│   └── uploads/
│       └── .gitkeep
└── tests/
    ├── __init__.py
    └── test_app.py
```

---

## Local Setup & Startup (Windows PowerShell)

### 1. Create and Activate Virtual Environment
If `.venv` does not exist yet:
```powershell
python -m venv .venv
```
Activate the virtual environment:
```powershell
.\.venv\Scripts\Activate.ps1
```

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and set a strong `SECRET_KEY`:
```powershell
Copy-Item .env.example .env
```

### 4. Initialize the Database & Sample Photographers
```powershell
flask --app app init-db
```
*(Note: The application also creates tables and seeds sample photographers idempotently on first startup without duplicating records.)*

### 5. Secure Administrator Setup
Administrator credentials are **never** hardcoded in source code. You can initialize an administrator in two ways:

- **Option A — Interactive CLI prompt (recommended):**
  ```powershell
  flask --app app init-admin
  ```
- **Option B — Environment variables in `.env` or PowerShell:**
  ```powershell
  $env:ADMIN_NAME="Studio Admin"
  $env:ADMIN_EMAIL="admin@yourdomain.com"
  $env:ADMIN_PASSWORD="YourStrongPassword123!"
  flask --app app init-admin
  ```

### 6. Start the Application
```powershell
python app.py
```
Open your browser and visit:
**http://127.0.0.1:5000**

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## AWS Cloud Deployment Architecture

CaptureMoments is structured for straightforward migration to AWS:

1. **Amazon EC2 (Application Tier):**
   - Run Flask behind Gunicorn (`gunicorn -w 4 -b 0.0.0.0:8000 app:app`) and an Nginx reverse proxy or Application Load Balancer.
   - Configure EC2 Security Groups to expose HTTP/HTTPS and use `/health` for ALB health checks.
2. **Amazon RDS (Database Tier):**
   - Provision an Amazon RDS PostgreSQL (or MySQL) instance in a private subnet.
   - Set `DATABASE_URL` in `.env` (e.g., `postgresql+psycopg2://user:pass@rds-endpoint:5432/capturemoments`). No model changes required.
3. **Amazon S3 (Media Storage Tier):**
   - `config.py` and `services/photographer_service.py` isolate `STORAGE_BACKEND`, `AWS_REGION`, and `AWS_S3_BUCKET` so uploaded portfolio media can switch from `local` to S3 cleanly.
4. **AWS CloudWatch (Monitoring & Logs):**
   - Forward Gunicorn/Flask stdout logs and EC2 metrics to CloudWatch Logs and configure alarms on `/health` status.
