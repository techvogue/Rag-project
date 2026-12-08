import axios from 'axios';

export const API_BASE: string = import.meta.env.VITE_API_BASE_URL;

// The session is an HttpOnly cookie. The custom header is the CSRF protection:
// other sites cannot send it.
export const CSRF_HEADERS = { 'X-Requested-With': 'insightflow' };

export const api = axios.create({
  baseURL: API_BASE,
  withCredentials: true,
  headers: CSRF_HEADERS,
});

let onSessionExpired: () => void = () => {};
export const setSessionExpiredHandler = (handler: () => void) => {
  onSessionExpired = handler;
};
export const notifySessionExpired = () => onSessionExpired();

api.interceptors.response.use(undefined, (error) => {
  if (axios.isAxiosError(error) && error.response?.status === 401) onSessionExpired();
  return Promise.reject(error);
});

export const errorMessage = (error: unknown, fallback: string): string => {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') return detail[0].msg;
  }
  return fallback;
};
