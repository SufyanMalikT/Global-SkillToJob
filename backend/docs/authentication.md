# Authentication & Authorization

**Current Status:** Implemented in `apps.accounts` using a custom email-based `User` model (`UUID` primary key), DRF, and `djangorestframework-simplejwt` with refresh-token blacklisting.

## 1. Custom User Model (`apps.accounts.models.User`)

- **Base class:** Extends `django.contrib.auth.models.AbstractUser` with `username = None`.
- **Primary key:** `UUIDField` (`uuid.uuid4`, non-editable).
- **Login identifier:** `email` (`EmailField`, unique, normalized to lowercase).
- **Roles (`User.Role`):**
  - `CANDIDATE` (default for public registration)
  - `EMPLOYER`
  - `ADMIN` (application-level role; does **not** automatically grant Django `is_staff` or `is_superuser` permissions)
- **Profile & status fields:** `first_name`, `last_name`, `email`, `role`, `is_active`, `date_joined`, `updated_at`.
- **Configured in `settings.py`:** `AUTH_USER_MODEL = 'accounts.User'`.

## 2. JWT Configuration (`backend/config/settings.py`)

- `REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES']`: `JWTAuthentication`
- `REST_FRAMEWORK['DEFAULT_PERMISSION_CLASSES']`: `IsAuthenticated`
- `SIMPLE_JWT`:
  - `ACCESS_TOKEN_LIFETIME`: `JWT_ACCESS_TOKEN_MINUTES` (default `15` minutes)
  - `REFRESH_TOKEN_LIFETIME`: `JWT_REFRESH_TOKEN_DAYS` (default `7` days)
  - `ROTATE_REFRESH_TOKENS`: `True`
  - `BLACKLIST_AFTER_ROTATION`: `True`
  - `AUTH_HEADER_TYPES`: `('Bearer',)`
  - `USER_ID_FIELD`: `'id'`

## 3. Authentication Flow & Security Rules

1. **Registration (`POST /api/v1/auth/register/`):** Public (`AllowAny`). Accepts `email`, `password`, `first_name`, `last_name`, and optional `role` (`CANDIDATE` or `EMPLOYER` only — `ADMIN` self-assignment is rejected). Validates password strength via Django's `AUTH_PASSWORD_VALIDATORS`, creates the user with `is_staff=False` and `is_superuser=False`, and returns `user` + `tokens` (`access`, `refresh`).
2. **Login (`POST /api/v1/auth/login/`):** Public (`AllowAny`). Authenticates normalized `email` and `password`, returning `user` + `tokens`.
3. **Refresh (`POST /api/v1/auth/refresh/`):** Public (`AllowAny`). Accepts a valid `refresh` token, returns a new `access` token and rotated `refresh` token, and blacklists the previous refresh token.
4. **Logout (`POST /api/v1/auth/logout/`):** Authenticated (`IsAuthenticated`). Accepts `refresh` and blacklists it so it cannot be reused.
5. **Profile (`GET`/`PATCH /api/v1/auth/me/`):** Authenticated (`IsAuthenticated`). Returns user details or updates only `first_name` and `last_name`; `email` and `role` cannot be modified through `/me/`.
