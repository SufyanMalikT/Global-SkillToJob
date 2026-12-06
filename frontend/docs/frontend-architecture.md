# Frontend Architecture

**Current Status:** Milestone 2 (Frontend Authentication & Testing) complete. React Router SPA routing, centralized `AuthProvider`, role-based route guards (`CANDIDATE`, `EMPLOYER`, `ADMIN`), Tailwind CSS v4 auth/profile/dashboard-placeholder pages, and Vitest + React Testing Library test suite are implemented.

## Folder Structure (`src/`)

- `assets/`: Static media, icons, and fonts.
- `components/ui/`: Generic UI primitives (for upcoming milestones).
- `components/common/`: Shared domain-agnostic components (for upcoming milestones).
- `features/auth/`: Authentication module:
  - `types.ts`, `tokenStorage.ts`, `validation.ts`, `authApi.ts`
  - `authContextInstance.ts`, `AuthContext.tsx`, `useAuth.ts`, `roleRoutes.ts`
  - `components/`: `LoginForm.tsx`, `RegisterForm.tsx`, `ProtectedRoute.tsx`, `RoleRoute.tsx`, `GuestOnlyRoute.tsx`
  - `pages/`: `LoginPage.tsx`, `RegisterPage.tsx`, `ProfilePage.tsx`, `CandidateDashboardPage.tsx`, `EmployerDashboardPage.tsx`, `AdminDashboardPage.tsx`, `UnauthorizedPage.tsx`
  - `__tests__/`: Unit, component, and integration tests
- `features/{assessments,submissions,passport,employers,opportunities}/`: Reserved for upcoming milestones.
- `hooks/`: Shared custom React hooks.
- `layouts/`: `AppLayout.tsx` authenticated navigation shell.
- `lib/`: Core configuration utilities (`env.ts` for `VITE_API_BASE_URL`).
- `services/`: Centralized API URL builder (`api.ts`).
- `test/`: Vitest setup (`setup.ts`).
- `types/`, `utils/`: Shared TypeScript types and pure utilities.

## Testing Setup

- **Test Runner:** Vitest (`jsdom` environment) configured in `vite.config.ts`.
- **Libraries:** `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`, `@vitest/coverage-v8`.
- **Commands:** `npm.cmd run test` and `npm.cmd run test:coverage`.
