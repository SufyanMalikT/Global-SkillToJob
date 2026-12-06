import { Link, useLocation, useNavigate } from 'react-router-dom';
import { LoginForm } from '../components/LoginForm';
import { getDashboardPathForRole } from '../roleRoutes';
import type { LoginPayload } from '../types';
import { useAuth } from '../useAuth';

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const fromPath = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname;

  const handleLogin = async (payload: LoginPayload) => {
    const user = await login(payload);
    navigate(fromPath || getDashboardPathForRole(user.role), { replace: true });
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <p className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
          Global Skill-To-Job OS
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">Sign in</h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Access your Talent Passport or employer workspace.
        </p>

        <div className="mt-6">
          <LoginForm onSubmit={handleLogin} />
        </div>

        <p className="mt-6 text-center text-sm text-slate-600">
          New to Global Skill-To-Job OS?{' '}
          <Link to="/register" className="font-semibold text-slate-900 underline-offset-2 hover:underline">
            Create an account
          </Link>
        </p>
      </section>
    </main>
  );
}
