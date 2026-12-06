# Feature Roadmap

**Current Status:** Phase 0 (Project Foundation) in progress.

## Phase 0 — Project Foundation (Current)
- Monorepo layout (`backend/`, `frontend/`, `docs/`)
- Django + DRF + SimpleJWT + PostgreSQL configuration
- 9 modular backend apps registered
- React + TypeScript + Vite + Tailwind CSS + ESLint/Prettier setup
- Environment templates, Git ignore rules, `AGENTS.md`, and foundational docs

## Phase 1 — Core Accounts & Authentication (Planned)
- Custom `User` model (`apps.accounts`) with role support (candidate, employer, reviewer)
- JWT registration, login, token refresh, and profile endpoints
- Frontend auth context/hooks and login/register flows

## Phase 2 — Assessments & Submissions (Planned)
- Practical challenge catalog and skill taxonomy (`apps.assessments`)
- Evidence/artifact submission workflow (`apps.submissions`)

## Phase 3 — Verification & Skill Passport (Planned)
- Rubric-based evaluation and verification records (`apps.verification`)
- Shareable, verifiable Skill Passport pages and APIs (`apps.passports`)

## Phase 4 — Employers, Opportunities & Analytics (Planned)
- Employer organization profiles and verified-talent search (`apps.employers`)
- Opportunity listings and skill-matched applications (`apps.opportunities`)
- Platform analytics and reporting (`apps.analytics`)
