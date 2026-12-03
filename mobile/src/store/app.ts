import * as SecureStore from "expo-secure-store";
import { create } from "zustand";

import { DEFAULT_API_URL, DEFAULT_DEMO, normalizeUrl } from "../config";
import type { Lang } from "../i18n";

const K = { token: "auth.token", disclaimer: "app.disclaimerAccepted", lang: "app.language", baby: "app.babyId", server: "app.serverUrl", demo: "app.demo" };

interface AppState {
  ready: boolean;
  token: string | null;
  disclaimerAccepted: boolean;
  language: Lang | null;
  babyId: number | null;
  serverUrl: string;
  demo: boolean;
  hydrate(): Promise<void>;
  setToken(t: string | null): Promise<void>;
  acceptDisclaimer(): Promise<void>;
  setLanguage(l: Lang): Promise<void>;
  setBabyId(id: number): Promise<void>;
  setServer(url: string, demo: boolean): Promise<void>;
}

async function save(key: string, value: string | null) {
  try {
    if (value === null) await SecureStore.deleteItemAsync(key);
    else await SecureStore.setItemAsync(key, value);
  } catch { /* storage unavailable (tests/web): keep in memory */ }
}

export const useApp = create<AppState>((set) => ({
  ready: false, token: null, disclaimerAccepted: false, language: null, babyId: null, serverUrl: DEFAULT_API_URL, demo: DEFAULT_DEMO,
  async hydrate() {
    const get = async (k: string) => { try { return await SecureStore.getItemAsync(k); } catch { return null; } };
    const [token, disc, lang, baby, server, demo] = await Promise.all(
      [get(K.token), get(K.disclaimer), get(K.lang), get(K.baby), get(K.server), get(K.demo)]);
    set({ ready: true, token, disclaimerAccepted: disc === "1", language: (lang as Lang) ?? null, babyId: baby ? Number(baby) : null,
          serverUrl: server ?? DEFAULT_API_URL, demo: demo === null ? DEFAULT_DEMO : demo === "1" });
  },
  async setToken(token) { set({ token }); await save(K.token, token); },
  async acceptDisclaimer() { set({ disclaimerAccepted: true }); await save(K.disclaimer, "1"); },
  async setLanguage(language) { set({ language }); await save(K.lang, language); },
  async setBabyId(babyId) { set({ babyId }); await save(K.baby, String(babyId)); },
  async setServer(url, demo) {
    const serverUrl = normalizeUrl(url);
    set({ serverUrl, demo, babyId: null });
    await Promise.all([save(K.server, serverUrl), save(K.demo, demo ? "1" : "0"), save(K.baby, null)]);
  },
}));
