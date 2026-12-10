import { STATIC_DEMO, staticKey } from "../lib/staticDemo";
import type { Dashboard, Filters, Heatmap, MethodologyFull, Notification, Ratings, User } from "../types/api";

const TOKEN_KEY = "rating_p191_token";

export const tokenStore = {
  get: () => (STATIC_DEMO ? "demo" : localStorage.getItem(TOKEN_KEY)),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Params = Record<string, string | number | null | undefined>;

async function request<T>(path: string, init: RequestInit = {}, params?: Params): Promise<T> {
  if (STATIC_DEMO) {
    if (path === "/auth/login") return { access_token: "demo" } as T;
    const res = await fetch(staticKey(path, params));
    if (!res.ok) throw new ApiError(res.status, "В демо-версии эти данные недоступны");
    return res.json() as Promise<T>;
  }
  const qs = new URLSearchParams();
  Object.entries(params ?? {}).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== "") qs.set(k, String(v));
  });
  const url = `/api${path}${qs.toString() ? `?${qs}` : ""}`;
  const token = tokenStore.get();
  const res = await fetch(url, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init.headers ?? {}),
    },
  });
  if (res.status === 401 && path !== "/auth/login") {
    tokenStore.clear();
    window.dispatchEvent(new Event("auth:logout"));
  }
  if (res.status === 204) return undefined as T;
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      /* пустое тело */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  login: (username: string, password: string) =>
    request<{ access_token: string }>("/auth/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  me: () => request<User>("/auth/me"),
  filters: () => request<Filters>("/meta/filters"),
  dashboard: (p: { period_id: number; station_id?: number | null; methodology_id?: number | null }) =>
    request<Dashboard>("/dashboard", {}, p),
  ratings: (p: {
    period_id: number; station_id?: number | null; methodology_id?: number | null; scope?: "all" | "class";
    station_class?: number | null; search?: string | null;
  }) => request<Ratings>("/ratings", {}, p),
  methodology: () => request<MethodologyFull>("/methodology"),
  notifications: (period_id: number) => request<Notification[]>("/notifications", {}, { period_id }),
  heatmap: (p: { period_id: number; station_id?: number | null; methodology_id?: number | null; station_class?: number | null }) =>
    request<Heatmap>("/analytics/heatmap", {}, p),
};

/** Скачивание файла с авторизацией (Excel-выгрузки). */
export async function download(path: string, params: Params, fallbackName: string) {
  if (STATIC_DEMO) {
    const href = staticKey(path.replace(/\.xlsx$/, ""), params, ".xlsx");
    const names: Record<string, string> = await fetch(staticKey("/filenames", {}))
      .then((r) => (r.ok ? r.json() : {}))
      .catch(() => ({}));
    const a = document.createElement("a");
    a.href = href;
    a.download = names[href.split("/").pop()!] ?? fallbackName;
    a.click();
    return;
  }
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== "") qs.set(k, String(v));
  });
  const token = tokenStore.get();
  const res = await fetch(`/api${path}?${qs}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new ApiError(res.status, res.statusText);
  const cd = res.headers.get("Content-Disposition") ?? "";
  const m = /filename\*=UTF-8''([^;]+)/.exec(cd);
  const name = m ? decodeURIComponent(m[1]) : fallbackName;
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
