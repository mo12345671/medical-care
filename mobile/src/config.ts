/** Build-time defaults. The server address and demo mode can be changed at runtime on the sign-in screen. */
export const DEFAULT_API_URL: string = normalizeUrl(process.env.EXPO_PUBLIC_API_URL ?? "");
export const DEFAULT_DEMO: boolean = process.env.EXPO_PUBLIC_MOCK === "1" || DEFAULT_API_URL === "";
export const STALE_AFTER_MS = 2 * 60 * 1000; // "no data for X minutes" banner

/** Trims spaces and trailing slashes and adds https:// when no scheme is given. */
export function normalizeUrl(u: string): string {
  const t = u.trim().replace(/\/+$/, "");
  if (!t) return "";
  return /^https?:\/\//i.test(t) ? t : `https://${t}`;
}

export const wsUrl = (apiUrl: string): string => apiUrl.replace(/^http/i, "ws");
