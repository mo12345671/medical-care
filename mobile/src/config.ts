export const API_URL: string = (process.env.EXPO_PUBLIC_API_URL ?? "http://10.0.2.2:8000").replace(/\/$/, "");
export const MOCK: boolean = process.env.EXPO_PUBLIC_MOCK === "1";
export const WS_URL: string = API_URL.replace(/^http/, "ws");
export const STALE_AFTER_MS = 2 * 60 * 1000; // "no data for X minutes" banner
