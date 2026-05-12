/**
 * Centralized Vite environment variable access.
 * All backend URLs and config should go through this file.
 */

function stripWrappingQuotes(value: string): string {
  const trimmed = value.trim();
  if ((trimmed.startsWith('"') && trimmed.endsWith('"')) || (trimmed.startsWith("'") && trimmed.endsWith("'"))) {
    return trimmed.slice(1, -1).trim();
  }
  return trimmed;
}

function normalizeApiBaseUrl(rawValue: unknown): string {
  if (typeof rawValue !== 'string' || !rawValue.trim()) {
    throw new Error(
      'VITE_API_BASE_URL is missing. Set it in frontend/.env.local, then restart the Vite dev server.'
    );
  }

  const value = stripWrappingQuotes(rawValue);

  try {
    const parsed = new URL(value);
    if (!/^https?:$/.test(parsed.protocol)) {
      throw new Error(`Unsupported API base URL protocol: ${parsed.protocol}`);
    }
    return parsed.toString().replace(/\/$/, '');
  } catch (error) {
    throw new Error(
      `Invalid VITE_API_BASE_URL value: ${value}. Expected an absolute URL such as http://localhost:8000. Restart Vite after changing .env.local.`
    );
  }
}

export function getApiBaseUrl(): string {
  return normalizeApiBaseUrl(import.meta.env.VITE_API_BASE_URL);
}

export function buildApiUrl(path: string): string {
  const baseUrl = getApiBaseUrl();
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  return new URL(normalizedPath, `${baseUrl}/`).toString();
}

export const API_BASE_URL = getApiBaseUrl();

export const config = {
  apiBaseUrl: API_BASE_URL,
  isDev: import.meta.env.DEV,
};
