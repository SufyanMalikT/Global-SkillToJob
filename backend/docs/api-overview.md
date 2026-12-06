# API Overview

**Current Status:** Authentication endpoints (`/api/v1/auth/`), candidate profile & skill endpoints (`/api/v1/candidate/`, `/api/v1/skills/`), and Django Admin (`/admin/`) are implemented. Other domain endpoints are planned and not yet implemented.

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

## Implemented Candidate & Skill Endpoints (`/api/v1/candidate/`, `/api/v1/skills/`)

All `/api/v1/candidate/*` endpoints require `IsCandidate` (`role == CANDIDATE`) and scope queries strictly to `request.user`.

| Method | Endpoint | Permission | Purpose |
| --- | --- | --- | --- |
| `GET`, `PATCH` | `/api/v1/candidate/profile/` | `IsCandidate` | Retrieve or update candidate profile & links |
| `GET`, `POST`, `PATCH`, `DELETE` | `/api/v1/candidate/educations/` | `IsCandidate` | Manage candidate education records |
| `GET`, `POST`, `PATCH`, `DELETE` | `/api/v1/candidate/experiences/` | `IsCandidate` | Manage candidate work experience records |
| `GET`, `POST`, `PATCH`, `DELETE` | `/api/v1/candidate/skills/` | `IsCandidate` | Manage self-reported candidate skills (`is_verified` read-only `False`) |
| `GET`, `POST`, `PATCH`, `DELETE` | `/api/v1/candidate/certifications/` | `IsCandidate` | Manage candidate certifications |
| `GET` | `/api/v1/skills/` | `IsAuthenticated` | List reusable skill catalog (`?search=`, `?category=`) |
| `POST` | `/api/v1/skills/` | `IsCandidate` | Add a new skill to the reusable catalog |

## Planned Endpoint Groups (Not Yet Implemented)

- `/api/v1/assessments/` — Skill assessment catalog and criteria (`apps.assessments`)
- `/api/v1/submissions/` — Candidate submissions and evidence (`apps.submissions`)
- `/api/v1/verification/` — Evaluation and verification records (`apps.verification`)
- `/api/v1/passports/` — Skill Passport retrieval and public verification (`apps.passports`)
- `/api/v1/employers/` — Employer profiles and talent search (`apps.employers`)
- `/api/v1/opportunities/` — Jobs, internships, and applications (`apps.opportunities`)
- `/api/v1/analytics/` — Platform reporting endpoints (`apps.analytics`)
