const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000/api';

function normalizeBaseUrl(url: string): string {
  return url.trim().replace(/\/+$/, '');
}

export const env = {
  apiBaseUrl: normalizeBaseUrl(import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL),
} as const;
