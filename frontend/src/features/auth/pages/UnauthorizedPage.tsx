import { Link } from 'react-router-dom';
import { getDashboardPathForRole } from '../roleRoutes';
import { useAuth } from '../useAuth';

export function UnauthorizedPage() {
  const { user } = useAuth();

  return (
    <section className="mx-auto max-w-lg rounded-xl border border-slate-200 bg-white p-8 text-center shadow-xs">
      <p className="text-xs font-semibold tracking-wider text-red-600 uppercase">Access Denied</p>
      <h1 className="mt-2 text-2xl font-bold text-slate-900">Unauthorized</h1>
      <p className="mt-2 text-sm text-slate-600">
        Your current role ({user?.role ?? 'unknown'}) does not have permission to view this page.
      </p>
      <div className="mt-6">
        <Link
          to={user ? getDashboardPathForRole(user.role) : '/login'}
          className="inline-flex rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
        >
          Return to your dashboard
        </Link>
      </div>
    </section>
  );
}
