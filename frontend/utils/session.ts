export type SessionUser = { id: string; email: string; full_name: string; role: string; department: string };

const TOKEN_KEY = 'sovereign_auth_token';
const USER_KEY = 'sovereign_user';
export const SESSION_EVENT = 'sovereign-session';

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

/** For display only. The server decides what the user may do. */
export function getUser(): SessionUser | null {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null');
  } catch {
    return null;
  }
}

export function saveSession(token: string, user: SessionUser) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  window.dispatchEvent(new Event(SESSION_EVENT));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  window.dispatchEvent(new Event(SESSION_EVENT));
}

/** Calls the backend as the signed-in user. A rejected token ends the session. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set('Authorization', `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(path, { ...init, headers });
  } catch {
    throw new Error('The server cannot be reached.');
  }
  if (res.status === 401 && token) clearSession();
  return res;
}

/** Reads the response body, or throws an Error with a message fit to show. */
export async function readJson(res: Response): Promise<any> {
  const body = await res.json().catch(() => null);
  if (res.ok && body !== null) return body;
  // FastAPI always answers in JSON; anything else is the Next.js proxy failing to reach it
  if (body === null) throw new Error(`The backend server is not responding (HTTP ${res.status}).`);
  const detail = body.detail;
  if (typeof detail === 'string') throw new Error(detail);
  if (typeof detail?.message === 'string') throw new Error(detail.message);
  if (Array.isArray(detail) && detail[0]?.msg) {
    throw new Error(detail.map((d: any) => `${d.loc?.[d.loc.length - 1]}: ${d.msg}`).join('. '));
  }
  throw new Error(`The request failed (HTTP ${res.status}).`);
}
