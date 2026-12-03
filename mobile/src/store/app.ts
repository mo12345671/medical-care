import * as SecureStore from "expo-secure-store";
import { create } from "zustand";

import type { Lang } from "../i18n";

const K = { token: "auth.token", disclaimer: "app.disclaimerAccepted", lang: "app.language", baby: "app.babyId" };

interface AppState {
  ready: boolean;
  token: string | null;
  disclaimerAccepted: boolean;
  language: Lang | null;
  babyId: number | null;
  hydrate(): Promise<void>;
  setToken(t: string | null): Promise<void>;
  acceptDisclaimer(): Promise<void>;
  setLanguage(l: Lang): Promise<void>;
  setBabyId(id: number): Promise<void>;
}

async function save(key: string, value: string | null) {
  try {
    if (value === null) await SecureStore.deleteItemAsync(key);
    else await SecureStore.setItemAsync(key, value);
  } catch { /* storage unavailable (tests/web): keep in memory */ }
}

export const useApp = create<AppState>((set) => ({
  ready: false, token: null, disclaimerAccepted: false, language: null, babyId: null,
  async hydrate() {
    const get = async (k: string) => { try { return await SecureStore.getItemAsync(k); } catch { return null; } };
    const [token, disc, lang, baby] = await Promise.all([get(K.token), get(K.disclaimer), get(K.lang), get(K.baby)]);
    set({ ready: true, token, disclaimerAccepted: disc === "1", language: (lang as Lang) ?? null, babyId: baby ? Number(baby) : null });
  },
  async setToken(token) { set({ token }); await save(K.token, token); },
  async acceptDisclaimer() { set({ disclaimerAccepted: true }); await save(K.disclaimer, "1"); },
  async setLanguage(language) { set({ language }); await save(K.lang, language); },
  async setBabyId(babyId) { set({ babyId }); await save(K.baby, String(babyId)); },
}));
