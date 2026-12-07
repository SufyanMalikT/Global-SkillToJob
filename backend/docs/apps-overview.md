# Django Apps Overview

All domain applications live inside `backend/apps/` and are registered in `INSTALLED_APPS` using the `apps.<name>` convention.

**Current Status:** `apps.accounts` (M1, M3), `apps.common` (shared base model & pagination), and `apps.assessments` (M5 Assessment Engine) are implemented. The remaining 6 domain apps remain clean skeletons for upcoming milestones.

| App | Package Path | Status | Responsibility |
| --- | --- | --- | --- |
| `accounts` | `apps.accounts` | **Implemented (M1, M3)** | Custom UUID/email `User` model, roles, JWT auth, candidate profiles, skills |
| `common` | `apps.common` | **Implemented (M3, M5)** | Shared `TimeStampedUUIDModel` and `StandardResultsSetPagination` |
| `assessments` | `apps.assessments` | **Implemented (M5)** | Practical skill assessments, tasks, rubric criteria, timed attempts, WIP responses |
| `submissions` | `apps.submissions` | Skeleton | User task submissions, attachments, and evidence metadata |
| `verification` | `apps.verification` | Skeleton | Skill verification workflows and evaluation records |
| `passports` | `apps.passports` | Skeleton | Verified Skill Passport generation, sharing, and validation |
| `employers` | `apps.employers` | Skeleton | Employer accounts, company profiles, and talent discovery |
| `opportunities` | `apps.opportunities` | Skeleton | Jobs, internships, skill requirements, and applications |
| `analytics` | `apps.analytics` | Skeleton | Platform-wide analytics, metrics, and reporting |
