import { Link } from 'react-router-dom';
import { useAuth } from '../useAuth';

export function CandidateDashboardPage() {
  const { user } = useAuth();

  return (
    <section className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <p className="text-xs font-semibold tracking-wider text-emerald-700 uppercase">
          Candidate Workspace (M2 Placeholder)
        </p>
        <h1 className="mt-2 text-2xl font-bold text-slate-900">
          Welcome, {user?.first_name} {user?.last_name}
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Authenticated as <span className="font-medium text-slate-900">{user?.email}</span> with
          role <span className="font-semibold text-slate-900">{user?.role}</span>.
        </p>
        <p className="mt-4 text-sm text-slate-600">
          Practical assessments, submissions, and Skill Passport views will be implemented in later
          milestones.
        </p>
        <div className="mt-5">
          <Link
            to="/profile"
            className="inline-flex rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
          >
            View profile
          </Link>
        </div>
      </div>
    </section>
  );
}
