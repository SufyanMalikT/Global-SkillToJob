# API Overview

**Current Status:** Authentication endpoints under `/api/v1/auth/` (`apps.accounts`) and Django Admin (`/admin/`) are implemented. Other domain endpoints are planned and not yet implemented.

## Authentication & Conventions

- **Base prefix:** `/api/v1/`
- **Authentication header:** `Authorization: Bearer <access_token>`
- **Default permission:** `IsAuthenticated` (endpoints for registration, login, and token refresh explicitly set `AllowAny`)

## Implemented Endpoints (`/api/v1/auth/`)

| Method | Endpoint | Permission | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register/` | `AllowAny` | Register a `CANDIDATE` or `EMPLOYER` account and issue JWT tokens |
| `POST` | `/api/v1/auth/login/` | `AllowAny` | Authenticate with email & password and obtain JWT tokens |
| `POST` | `/api/v1/auth/refresh/` | `AllowAny` | Obtain a new access token (rotates and blacklists old refresh token) |
| `POST` | `/api/v1/auth/logout/` | `IsAuthenticated` | Blacklist the provided refresh token |
| `GET` | `/api/v1/auth/me/` | `IsAuthenticated` | Retrieve authenticated user details |
| `PATCH` | `/api/v1/auth/me/` | `IsAuthenticated` | Update permitted profile fields (`first_name`, `last_name`) |

## Planned Endpoint Groups (Not Yet Implemented)

- `/api/v1/assessments/` — Skill assessment catalog and criteria (`apps.assessments`)
- `/api/v1/submissions/` — Candidate submissions and evidence (`apps.submissions`)
- `/api/v1/verification/` — Evaluation and verification records (`apps.verification`)
- `/api/v1/passports/` — Skill Passport retrieval and public verification (`apps.passports`)
- `/api/v1/employers/` — Employer profiles and talent search (`apps.employers`)
- `/api/v1/opportunities/` — Jobs, internships, and applications (`apps.opportunities`)
- `/api/v1/analytics/` — Platform reporting endpoints (`apps.analytics`)
