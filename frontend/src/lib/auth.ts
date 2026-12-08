export type AuthUser = {
  id: string;
  email: string;
  role: string;
};

export type LoginResponse = {
  access_token: string;
  user: AuthUser;
};

export type RegisterResponse = AuthUser;

const TOKEN_KEY = "his.accessToken";
const USER_KEY = "his.user";
const ORGANIZATION_KEY = "his.organizationId";

export function saveSession(session: LoginResponse) {
  localStorage.setItem(TOKEN_KEY, session.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(session.user));
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function getUser(): AuthUser | null {
  const value = localStorage.getItem(USER_KEY);
  if (!value) return null;
  try {
    return JSON.parse(value) as AuthUser;
  } catch {
    return null;
  }
}

export function saveOrganizationId(id: string) {
  localStorage.setItem(ORGANIZATION_KEY, id);
}

export function getOrganizationId() {
  return localStorage.getItem(ORGANIZATION_KEY);
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  localStorage.removeItem(ORGANIZATION_KEY);
}

export function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return headers;
}

export function organizationHeaders(extra?: HeadersInit): Headers {
  const headers = authHeaders(extra);
  const organizationId = getOrganizationId();
  if (organizationId) headers.set("X-Organization-ID", organizationId);
  return headers;
}
