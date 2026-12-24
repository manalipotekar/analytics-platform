export type User = { id: number; username: string; role: "admin" | "manager" | "analyst"; region: number | null };
export type Page<T> = { count: number; results: T[] };

let accessToken = ""; // memory only, so it is never in localStorage
let refreshing: Promise<boolean> | null = null;
let onExpired = () => {};
export const setOnExpired = (handler: () => void) => { onExpired = handler; };

async function doRefresh() {
  const response = await fetch("/api/auth/refresh/", { method: "POST" });
  accessToken = response.ok ? (await response.json()).access : "";
  return response.ok;
}

// Refresh tokens rotate, so parallel 401s (and other tabs) must take turns.
export function refresh(): Promise<boolean> {
  refreshing ??= (async () =>
    navigator.locks ? await navigator.locks.request("refresh", doRefresh) : await doRefresh()
  )().finally(() => { refreshing = null; });
  return refreshing;
}

export async function apiFetch(url: string, init: RequestInit = {}): Promise<Response> {
  const send = () => fetch(url, { ...init, headers: { ...init.headers, Authorization: `Bearer ${accessToken}` } });
  let response = await send();
  if (response.status === 401) {
    if (await refresh()) response = await send();
    else onExpired();
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${response.status})`);
  }
  return response;
}

export const getJson = async <T,>(url: string): Promise<T> => (await apiFetch(url)).json();

export async function download(url: string, filename: string) {
  const blob = await (await apiFetch(url)).blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  URL.revokeObjectURL(link.href);
}

export async function login(username: string, password: string) {
  const response = await fetch("/api/auth/login/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail ?? "Login failed");
  accessToken = (await response.json()).access;
}

export async function logout() {
  await fetch("/api/auth/logout/", { method: "POST" });
  accessToken = "";
}
