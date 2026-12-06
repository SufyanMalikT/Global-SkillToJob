# Database Design

**Current Status:** PostgreSQL (`django.db.backends.postgresql`) is connected and migrated with Django's core tables, `token_blacklist` tables, and `apps.accounts` (`accounts_user`). Other domain models have not been created yet.

## 1. Engine & Connection Configuration

- **Engine:** PostgreSQL (configured via `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` in `backend/.env`).
- **Driver:** `psycopg` v3 (`psycopg[binary]`).

## 2. Implemented Schema (`apps.accounts`)

- **`accounts_user` (`AUTH_USER_MODEL = 'accounts.User'`):**
  - `id`: `UUIDField` (primary key, `uuid4`)
  - `email`: `EmailField` (unique, login identifier)
  - `password`: hashed password (`AbstractUser`)
  - `first_name`, `last_name`: `CharField`
  - `role`: `CharField` (`CANDIDATE`, `EMPLOYER`, `ADMIN`; indexed)
  - `is_active`, `is_staff`, `is_superuser`, `date_joined`, `last_login`, `updated_at`
- **SimpleJWT Token Blacklist (`token_blacklist`):**
  - Stores outstanding and blacklisted refresh tokens for rotation and `/api/v1/auth/logout/`.

## 3. Planned Core Entities (Not Yet Implemented)

1. **Assessments (`apps.assessments`):** Skill categories, practical challenges, evaluation rubrics.
2. **Submissions (`apps.submissions`):** Candidate task attempts, uploaded/linked evidence, submission status.
3. **Verification (`apps.verification`):** Reviewer evaluations, scorecards, verification timestamps, audit trail.
4. **Passports (`apps.passports`):** Issued Skill Passports, verified skill badges, public verification tokens.
5. **Employers & Opportunities (`apps.employers`, `apps.opportunities`):** Employer profiles, job/internship listings, required skills, candidate applications.
6. **Analytics (`apps.analytics`):** Event logs or aggregated reporting snapshots.
