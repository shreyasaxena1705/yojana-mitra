// The only place that talks HTTP. Access token lives in memory; the refresh token is an
// httpOnly cookie the browser sends to /api/v1/auth/* only.
import type { ApiErrorBody, AuthResult, Envelope } from "@/types/api";

const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details: { field: string; issue: string }[] = [],
    public requestId?: string,
  ) {
    super(message);
  }
  fieldErrors(): Record<string, string> {
    return Object.fromEntries(this.details.map((d) => [d.field, d.issue]));
  }
}

let accessToken: string | null = null;
let currentLang: "en" | "hi" = "en";
let onSessionExpired: (() => void) | null = null;
let refreshing: Promise<AuthResult | null> | null = null;

export const tokenStore = {
  set(token: string | null) { accessToken = token; },
  get() { return accessToken; },
  onExpired(cb: () => void) { onSessionExpired = cb; },
};

export const langStore = {
  set(lang: "en" | "hi") { currentLang = lang; },
  get() { return currentLang; },
};

async function parse<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  const body = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const err = (body as ApiErrorBody | null)?.error;
    throw new ApiError(res.status, err?.code ?? "ERROR",
      err?.message ?? (res.status >= 500 ? "The server had a problem. Please try again." : "Request failed."),
      err?.details ?? [], err?.request_id);
  }
  return (body as Envelope<T>).data;
}

export async function refreshSession(): Promise<AuthResult | null> {
  if (!refreshing) {
    refreshing = fetch(`${BASE}/auth/refresh`, { method: "POST", credentials: "same-origin" })
      .then(async (res) => (res.ok ? parse<AuthResult>(res) : null))
      .catch(() => null)
      .then((r) => { accessToken = r?.access_token ?? null; return r; })
      .finally(() => { setTimeout(() => { refreshing = null; }, 0); });
  }
  return refreshing;
}

type Options = { method?: string; body?: unknown; form?: FormData; query?: Record<string, unknown>; signal?: AbortSignal };

export async function api<T>(path: string, opts: Options = {}, retry = true): Promise<T> {
  const url = new URL(BASE + path, window.location.origin);
  Object.entries(opts.query ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  });
  const headers: Record<string, string> = { "Accept-Language": currentLang };
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  let res: Response;
  try {
    res = await fetch(url.pathname + url.search, {
      method: opts.method ?? "GET", headers, credentials: "same-origin", signal: opts.signal,
      body: opts.form ?? (opts.body !== undefined ? JSON.stringify(opts.body) : undefined),
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, "NETWORK", "Could not reach the server. Check your connection and try again.");
  }
  if (res.status === 401 && retry && accessToken && !path.startsWith("/auth/")) {
    const r = await refreshSession();
    if (r) return api<T>(path, opts, false);
    onSessionExpired?.();
  }
  return parse<T>(res);
}
