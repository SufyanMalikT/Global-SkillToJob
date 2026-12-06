import { Link, useNavigate } from 'react-router-dom';
import { RegisterForm } from '../components/RegisterForm';
import { getDashboardPathForRole } from '../roleRoutes';
import type { RegisterPayload } from '../types';
import { useAuth } from '../useAuth';

export function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();

  const handleRegister = async (payload: RegisterPayload) => {
    const user = await register(payload);
    navigate(getDashboardPathForRole(user.role), { replace: true });
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <section className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <p className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
          Global Skill-To-Job OS
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
          Create your account
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Register as a Candidate or Employer to continue.
        </p>

        <div className="mt-6">
          <RegisterForm onSubmit={handleRegister} />
        </div>

        <p className="mt-6 text-center text-sm text-slate-600">
          Already have an account?{' '}
          <Link to="/login" className="font-semibold text-slate-900 underline-offset-2 hover:underline">
            Sign in
          </Link>
        </p>
      </section>
    </main>
  );
}
