import { useState, type FormEvent } from 'react';
import { AuthApiError } from '../authApi';
import { useAuth } from '../useAuth';
import { validateProfileForm, type ProfileFormValues, type ValidationErrors } from '../validation';

export function ProfilePage() {
  const { user, updateProfile } = useAuth();
  const [values, setValues] = useState<ProfileFormValues>({
    first_name: user?.first_name ?? '',
    last_name: user?.last_name ?? '',
  });
  const [errors, setErrors] = useState<ValidationErrors<ProfileFormValues>>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSuccessMessage(null);

    const validationErrors = validateProfileForm(values);
    if (Object.keys(validationErrors).length > 0) {
      setErrors(validationErrors);
      return;
    }

    setIsSubmitting(true);
    setServerError(null);

    try {
      await updateProfile({
        first_name: values.first_name.trim(),
        last_name: values.last_name.trim(),
      });
      setSuccessMessage('Profile updated successfully.');
    } catch (error) {
      if (error instanceof AuthApiError) {
        setServerError(error.message);
      } else {
        setServerError('Unable to update profile. Please try again.');
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  if (!user) {
    return null;
  }

  return (
    <section className="mx-auto max-w-2xl space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h1 className="text-2xl font-bold text-slate-900">Your Profile</h1>
        <p className="mt-1 text-sm text-slate-600">
          Account details retrieved from the backend authentication service.
        </p>

        <dl className="mt-6 grid grid-cols-1 gap-4 rounded-lg bg-slate-50 p-4 sm:grid-cols-2">
          <div>
            <dt className="text-xs font-medium text-slate-500 uppercase">Email</dt>
            <dd className="mt-1 text-sm font-semibold text-slate-900">{user.email}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500 uppercase">Role</dt>
            <dd className="mt-1 text-sm font-semibold text-slate-900">{user.role}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500 uppercase">User ID</dt>
            <dd className="mt-1 font-mono text-xs text-slate-700">{user.id}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-slate-500 uppercase">Joined</dt>
            <dd className="mt-1 text-sm text-slate-700">
              {new Date(user.date_joined).toLocaleDateString()}
            </dd>
          </div>
        </dl>

        <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
          {serverError && (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              {serverError}
            </div>
          )}

          {successMessage && (
            <div
              role="status"
              className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700"
            >
              {successMessage}
            </div>
          )}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="profile-first-name"
                className="block text-sm font-medium text-slate-700"
              >
                First name
              </label>
              <input
                id="profile-first-name"
                name="first_name"
                type="text"
                autoComplete="given-name"
                required
                value={values.first_name}
                onChange={(e) => {
                  setValues((prev) => ({ ...prev, first_name: e.target.value }));
                  if (errors.first_name) {
                    setErrors((prev) => ({ ...prev, first_name: undefined }));
                  }
                }}
                aria-invalid={Boolean(errors.first_name)}
                aria-describedby={errors.first_name ? 'profile-first-name-error' : undefined}
                className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-xs focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              />
              {errors.first_name && (
                <p id="profile-first-name-error" className="mt-1 text-xs font-medium text-red-600">
                  {errors.first_name}
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="profile-last-name"
                className="block text-sm font-medium text-slate-700"
              >
                Last name
              </label>
              <input
                id="profile-last-name"
                name="last_name"
                type="text"
                autoComplete="family-name"
                required
                value={values.last_name}
                onChange={(e) => {
                  setValues((prev) => ({ ...prev, last_name: e.target.value }));
                  if (errors.last_name) {
                    setErrors((prev) => ({ ...prev, last_name: undefined }));
                  }
                }}
                aria-invalid={Boolean(errors.last_name)}
                aria-describedby={errors.last_name ? 'profile-last-name-error' : undefined}
                className="mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 shadow-xs focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/15"
              />
              {errors.last_name && (
                <p id="profile-last-name-error" className="mt-1 text-xs font-medium text-red-600">
                  {errors.last_name}
                </p>
              )}
            </div>
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting ? 'Saving...' : 'Save changes'}
          </button>
        </form>
      </div>
    </section>
  );
}
