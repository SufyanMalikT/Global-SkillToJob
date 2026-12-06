# Global Skill-To-Job OS — Backend

Django + Django REST Framework + PostgreSQL backend for **Global Skill-To-Job OS (Talent Passport)**.

**Current Status:** Milestone 1 (Backend Core & Authentication) complete. Custom UUID/email `User` model (`apps.accounts`), PostgreSQL migrations, DRF + SimpleJWT (with refresh-token blacklisting), and `/api/v1/auth/` endpoints are implemented and tested. Other domain apps remain skeletons.

## Prerequisites

- Python 3.14+
- PostgreSQL 15+

## Setup Instructions

### 1. Activate the Virtual Environment

A Python virtual environment already exists at the repository root (`../env/`):

```powershell
# From repository root (PowerShell)
.\env\Scripts\Activate.ps1
```

*(If creating a fresh environment instead, run `python -m venv .venv` inside `backend/` and activate `.venv\Scripts\Activate.ps1`.)*

### 2. Install Dependencies

From `backend/` (with virtual environment active):

```powershell
pip install -r requirements\dev.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` if needed and update values for your local PostgreSQL instance:

```powershell
Copy-Item .env.example .env
```

See `.env.example` for all supported variables (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `CORS_ALLOWED_ORIGINS`, JWT lifetimes).

### 4. PostgreSQL Database Setup

Ensure PostgreSQL is running locally and create the database referenced by `DB_NAME` in `backend/.env` (default: `skilltojob_dev`).

### 5. Run Checks, Migrations, Tests & Development Server

From `backend/`:

```powershell
python manage.py check
python manage.py migrate
python manage.py test
python manage.py runserver
```

The API server will run at `http://127.0.0.1:8000/`.
