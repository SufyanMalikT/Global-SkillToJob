# Backend Testing Guide

**Current Status:** Test scaffolding exists in each app (`apps/<app>/tests.py`) and at the project level (`backend/tests/`). No feature tests are written yet because domain models and endpoints are not yet implemented.

## Running Checks & Tests

From the repository root (using the project virtual environment `env/`):

```powershell
# Django configuration & system check (does not require DB connection)
.\env\Scripts\python.exe backend\manage.py check

# Run Django test suite (requires running PostgreSQL instance)
.\env\Scripts\python.exe backend\manage.py test
```

## Testing Conventions

- **App-level unit/API tests:** Place inside `backend/apps/<app>/tests/` (or `tests.py`).
- **Cross-app integration tests:** Place inside `backend/tests/`.
- **Database parity:** Django's test runner creates a temporary test database in PostgreSQL using the configured `DB_*` credentials.
- Test permission boundaries (`401` unauthenticated, `403` unauthorized), serializer validation, and core service logic.
