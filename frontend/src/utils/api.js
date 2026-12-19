/**
 * Centralized API base URL configuration.
 * In development: defaults to ${API_BASE_URL}
 * In production (Vercel): uses VITE_API_BASE_URL environment variable
 */
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "https://saas-backend-wotu.onrender.com").replace(/\/$/, "");

export function buildApiUrl(path) {
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${cleanPath}`;
}

export function apiClient(path, options) {
  const url = /^https?:\/\//i.test(path) ? path : buildApiUrl(path);
  return fetch(url, options);
}

export async function apiJson(path, options = {}) {
  const response = await apiClient(path, options);
  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(data?.detail || `Request failed (${response.status})`);
    error.response = { status: response.status, data };
    throw error;
  }
  return data;
}

export function apiPost(path, body, options = {}) {
  return apiJson(path, {
    ...options,
    method: "POST",
    headers: { "Content-Type": "application/json", ...options.headers },
    body: JSON.stringify(body),
  });
}
