# Django Apps Overview

All domain applications live inside `backend/apps/` and are registered in `INSTALLED_APPS` using the `apps.<name>` convention.

**Current Status:** `apps.accounts` implements the custom `User` model, Django Admin registration, and `/api/v1/auth/` JWT endpoints. All other 8 apps remain clean skeletons for upcoming milestones.

| App | Package Path | Status | Responsibility |
| --- | --- | --- | --- |
| `accounts` | `apps.accounts` | **Implemented (M1)** | Custom UUID/email `User` model, roles, JWT auth, `/me/` profile |
| `common` | `apps.common` | Skeleton | Shared abstract base models, utilities, pagination, and permissions |
| `assessments` | `apps.assessments` | Skeleton | Practical skill challenges, domains, and evaluation rubrics |
| `submissions` | `apps.submissions` | Skeleton | User task submissions, attachments, and evidence metadata |
| `verification` | `apps.verification` | Skeleton | Skill verification workflows and evaluation records |
| `passports` | `apps.passports` | Skeleton | Verified Skill Passport generation, sharing, and validation |
| `employers` | `apps.employers` | Skeleton | Employer accounts, company profiles, and talent discovery |
| `opportunities` | `apps.opportunities` | Skeleton | Jobs, internships, skill requirements, and applications |
| `analytics` | `apps.analytics` | Skeleton | Platform-wide analytics, metrics, and reporting |
