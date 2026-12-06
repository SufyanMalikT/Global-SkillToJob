import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './features/auth/AuthContext';
import { GuestOnlyRoute } from './features/auth/components/GuestOnlyRoute';
import { ProtectedRoute } from './features/auth/components/ProtectedRoute';
import { RoleRoute } from './features/auth/components/RoleRoute';
import { AdminDashboardPage } from './features/auth/pages/AdminDashboardPage';
import { CandidateDashboardPage } from './features/auth/pages/CandidateDashboardPage';
import { EmployerDashboardPage } from './features/auth/pages/EmployerDashboardPage';
import { LoginPage } from './features/auth/pages/LoginPage';
import { ProfilePage } from './features/auth/pages/ProfilePage';
import { RegisterPage } from './features/auth/pages/RegisterPage';
import { UnauthorizedPage } from './features/auth/pages/UnauthorizedPage';
import { getDashboardPathForRole } from './features/auth/roleRoutes';
import { useAuth } from './features/auth/useAuth';
import { AppLayout } from './layouts/AppLayout';

function RootRedirect() {
  const { user, isAuthenticated, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
        <p className="text-sm font-medium text-slate-600" role="status">
          Loading...
        </p>
      </div>
    );
  }

  if (isAuthenticated && user) {
    return <Navigate to={getDashboardPathForRole(user.role)} replace />;
  }

  return <Navigate to="/login" replace />;
}

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<RootRedirect />} />

      <Route element={<GuestOnlyRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route element={<AppLayout />}>
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/unauthorized" element={<UnauthorizedPage />} />

          <Route element={<RoleRoute allowedRoles={['CANDIDATE']} />}>
            <Route path="/candidate/dashboard" element={<CandidateDashboardPage />} />
          </Route>

          <Route element={<RoleRoute allowedRoles={['EMPLOYER']} />}>
            <Route path="/employer/dashboard" element={<EmployerDashboardPage />} />
          </Route>

          <Route element={<RoleRoute allowedRoles={['ADMIN']} />}>
            <Route path="/admin/dashboard" element={<AdminDashboardPage />} />
          </Route>
        </Route>
      </Route>

      <Route path="*" element={<RootRedirect />} />
    </Routes>
  );
}

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
