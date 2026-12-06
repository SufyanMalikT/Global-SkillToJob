import { Link, Outlet, useNavigate } from 'react-router-dom';
import { getDashboardPathForRole } from '../features/auth/roleRoutes';
import { useAuth } from '../features/auth/useAuth';

export function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate('/login', { replace: true });
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-6">
            <Link
              to={user ? getDashboardPathForRole(user.role) : '/login'}
              className="text-base font-bold tracking-tight text-slate-900"
            >
              Global Skill-To-Job OS
            </Link>

            {user && (
              <nav aria-label="Main navigation" className="flex items-center gap-4 text-sm">
                <Link
                  to={getDashboardPathForRole(user.role)}
                  className="font-medium text-slate-600 hover:text-slate-900"
                >
                  Dashboard
                </Link>
                <Link to="/profile" className="font-medium text-slate-600 hover:text-slate-900">
                  Profile
                </Link>
              </nav>
            )}
          </div>

          {user && (
            <div className="flex items-center gap-3">
              <div className="text-right">
                <p className="text-xs font-semibold text-slate-900">{user.email}</p>
                <p className="text-[11px] font-medium tracking-wide text-slate-500 uppercase">
                  {user.role}
                </p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
              >
                Log out
              </button>
            </div>
          )}
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
        <Outlet />
      </main>
    </div>
  );
}
