/** Fetch wrapper: bearer token, uniform error envelope, one silent refresh on 401 (AUTH-TC-21/22). */

export const API_URL: string =
  (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
  }
}

let accessToken: string | null = null;
let onAuthLost: () => void = () => {};

export function setAccessToken(token: string | null) {
  accessToken = token;
}
export function getAccessToken() {
  return accessToken;
}
export function setOnAuthLost(fn: () => void) {
  onAuthLost = fn;
}

export async function refreshAccessToken(): Promise<string | null> {
  const res = await fetch(`${API_URL}/api/v1/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });
  if (!res.ok) return null;
  const body = await res.json();
  accessToken = body.access_token;
  return accessToken;
}

async function parse(res: Response) {
  if (res.status === 204) return undefined;
  const text = await res.text();
  return text ? JSON.parse(text) : undefined;
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const doFetch = () => {
    const headers = new Headers(init.headers);
    if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
    let body = init.body;
    if (init.json !== undefined) {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(init.json);
    }
    return fetch(`${API_URL}${path}`, { ...init, headers, body, credentials: "include" });
  };

  let res = await doFetch();
  if (res.status === 401 && !path.startsWith("/api/v1/auth/")) {
    const token = await refreshAccessToken();
    if (token) {
      res = await doFetch();
    } else {
      onAuthLost();
    }
  }
  const body = await parse(res);
  if (!res.ok) {
    const err = body?.error ?? {};
    throw new ApiError(res.status, err.code ?? "HTTP_ERROR", err.message ?? res.statusText, err.details);
  }
  return body as T;
}
