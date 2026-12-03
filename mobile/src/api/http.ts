import { wsUrl } from "../config";
import type { Alert, Analysis, Api, Baby, Device, Latest, LiveEvent, Reading, SystemInfo } from "./types";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export function createHttpApi(getBaseUrl: () => string, getToken: () => string | null, onUnauthorized: () => void): Api {
  async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
    const token = getToken();
    const base = getBaseUrl();
    if (!base) throw new ApiError(0, "No server address set");
    let res: Response;
    try {
      res = await fetch(`${base}${path}`, {
        method,
        headers: { "Content-Type": "application/json", "ngrok-skip-browser-warning": "1", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch {
      throw new ApiError(0, `Cannot reach the server at ${base}`);
    }
    if (res.status === 401 && token) onUnauthorized();
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail ?? detail; } catch { /* ignore */ }
      throw new ApiError(res.status, typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
  }
  const q = (o: Record<string, string | undefined>) =>
    "?" + Object.entries(o).filter(([, v]) => v !== undefined).map(([k, v]) => `${k}=${encodeURIComponent(v!)}`).join("&");

  return {
    login: async (email, password) => (await call<{ access_token: string }>("POST", "/auth/login", { email, password })).access_token,
    register: async (email, password, language) =>
      (await call<{ access_token: string }>("POST", "/auth/register", { email, password, language })).access_token,
    babies: () => call<Baby[]>("GET", "/babies"),
    createBaby: (b) => call<Baby>("POST", "/babies", b),
    updateBaby: (id, b) => call<Baby>("PATCH", `/babies/${id}`, b),
    latest: (id) => call<Latest>("GET", `/babies/${id}/latest`),
    readings: async (id, start, end) => (await call<{ items: Reading[] }>("GET", `/babies/${id}/readings${q({ start, end })}`)).items,
    analyses: async (id, start) => (await call<{ items: Analysis[] }>("GET", `/babies/${id}/analyses${q({ start })}`)).items,
    alerts: async (id, state) => (await call<{ items: Alert[] }>("GET", `/babies/${id}/alerts${q({ state })}`)).items,
    acknowledge: (id) => call<Alert>("POST", `/alerts/${id}/acknowledge`),
    resolve: (id) => call<Alert>("POST", `/alerts/${id}/resolve`),
    devices: () => call<Device[]>("GET", "/devices"),
    addDevice: (device_id, baby_id, label) => call<Device>("POST", "/devices", { device_id, baby_id, label }),
    unlinkDevice: (id) => call<void>("DELETE", `/devices/${id}`),
    setInterval: (id, seconds) => call<{ sent: boolean }>("POST", `/devices/${id}/commands`, { cmd: "set_interval", seconds }),
    registerPushToken: (token) => call<void>("POST", "/push-tokens", { token, platform: "android" }),
    systemInfo: () => call<SystemInfo>("GET", "/system/info"),
    subscribe(babyId, token, onEvent, onConn) {
      let ws: WebSocket | null = null;
      let closed = false;
      let delay = 1000;
      let ping: ReturnType<typeof setInterval> | undefined;
      let retry: ReturnType<typeof setTimeout> | undefined;
      const open = () => {
        ws = new WebSocket(`${wsUrl(getBaseUrl())}/ws/babies/${babyId}?token=${encodeURIComponent(token)}`);
        ws.onopen = () => { delay = 1000; onConn(true); ping = setInterval(() => ws?.send("ping"), 25000); };
        ws.onmessage = (m) => { try { onEvent(JSON.parse(String(m.data)) as LiveEvent); } catch { /* ignore */ } };
        ws.onclose = () => {
          onConn(false);
          if (ping) clearInterval(ping);
          if (!closed) { retry = setTimeout(open, delay); delay = Math.min(delay * 2, 30000); }  // backoff reconnect
        };
        ws.onerror = () => ws?.close();
      };
      open();
      return () => { closed = true; if (retry) clearTimeout(retry); if (ping) clearInterval(ping); ws?.close(); };
    },
  };
}
