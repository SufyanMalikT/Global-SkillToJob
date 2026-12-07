# API Overview

**Current Status:** Authentication (`/api/v1/auth/`), candidate profile & skill (`/api/v1/candidate/`, `/api/v1/skills/`), Assessment Engine (`/api/v1/admin/assessments/`, `/api/v1/assessments/`, `/api/v1/attempts/`), and Django Admin (`/admin/`) endpoints are implemented. Submission, verification, passport, employer, opportunity, and analytics endpoints remain planned.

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

## Implemented Assessment Engine Endpoints (`apps.assessments`)

### Admin Assessment Management (`/api/v1/admin/assessments/`)

All admin endpoints require `IsAdmin` (`role == ADMIN`).

**Published Assessment Integrity Policy:**
- While in `DRAFT` (with zero attempts), administrators can freely modify metadata, linked skills, tasks, and evaluation criteria, or delete the assessment.
- Publishing (`POST .../publish/`) requires at least one configured task.
- A `PUBLISHED` assessment cannot be deleted directly (it must be archived first) and cannot lose its final remaining task (`tasks.count() >= 1`).
- Once **any** candidate attempt exists for an assessment, its metadata, linked skills, tasks, and evaluation criteria are **strictly locked (immutable)** and deletion is blocked (`400 Bad Request`). Administrators can still call `POST .../archive/` to retire the assessment from candidate discovery while keeping existing attempts consistent.
- `ARCHIVED` assessments are read-only historical records (`PATCH`/`PUT` and task/criterion mutations are rejected).

| Method | Endpoint | Permission | Purpose |
| --- | --- | --- | --- |
| `GET`, `POST` | `/api/v1/admin/assessments/` | `IsAdmin` | List (`?status=`, `?difficulty=`, `?search=`) or create assessments |
| `GET`, `PATCH`, `PUT`, `DELETE` | `/api/v1/admin/assessments/<id>/` | `IsAdmin` | Retrieve, update, or delete an assessment |
| `POST` | `/api/v1/admin/assessments/<id>/publish/` | `IsAdmin` | Publish a `DRAFT` assessment (requires at least one task) |
| `POST` | `/api/v1/admin/assessments/<id>/archive/` | `IsAdmin` | Archive an assessment |
| `GET`, `POST` | `/api/v1/admin/assessments/<id>/tasks/` | `IsAdmin` | List or add tasks (`MULTIPLE_CHOICE`, `SHORT_ANSWER`, `PRACTICAL_TEXT`) |
| `GET`, `PATCH`, `PUT`, `DELETE` | `/api/v1/admin/assessments/<id>/tasks/<task_id>/` | `IsAdmin` | Retrieve, update, or remove a task |
| `GET`, `POST` | `/api/v1/admin/assessments/<id>/tasks/<task_id>/criteria/` | `IsAdmin` | List or add evaluation criteria on a task |
| `GET`, `PATCH`, `PUT`, `DELETE` | `/api/v1/admin/assessments/<id>/tasks/<task_id>/criteria/<criterion_id>/` | `IsAdmin` | Retrieve, update, or remove an evaluation criterion |

### Candidate Discovery & Timed Attempts (`/api/v1/assessments/`, `/api/v1/attempts/`)

All candidate assessment and attempt endpoints require `IsCandidate` (`role == CANDIDATE`). Answer keys (`correct_option_id`) are never exposed in candidate responses.

| Method | Endpoint | Permission | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/v1/assessments/` | `IsCandidate` | Paginated published assessment catalog (`?search=`, `?skill=`, `?difficulty=`) |
| `GET` | `/api/v1/assessments/<id>/` | `IsCandidate` | View published assessment instructions, sanitized tasks, and rubric criteria |
| `POST` | `/api/v1/assessments/<id>/start/` | `IsCandidate` | Start a new timed `IN_PROGRESS` attempt (enforces single active attempt and `max_attempts`) |
| `GET` | `/api/v1/attempts/` | `IsCandidate` | List authenticated candidate's attempts (`?assessment=`) |
| `GET` | `/api/v1/attempts/<id>/` | `IsCandidate` | Retrieve own attempt state and saved `AttemptResponse` records |
| `GET`, `POST`, `PUT` | `/api/v1/attempts/<id>/responses/` | `IsCandidate` | List or save/upsert work-in-progress task responses for an active non-expired attempt |

## Planned Endpoint Groups (Not Yet Implemented)

- `/api/v1/submissions/` — Final assessment submissions, files, and evidence (`apps.submissions`)
- `/api/v1/verification/` — Evaluation and verification records (`apps.verification`)
- `/api/v1/passports/` — Skill Passport retrieval and public verification (`apps.passports`)
- `/api/v1/employers/` — Employer profiles and talent search (`apps.employers`)
- `/api/v1/opportunities/` — Jobs, internships, and applications (`apps.opportunities`)
- `/api/v1/analytics/` — Platform reporting endpoints (`apps.analytics`)
