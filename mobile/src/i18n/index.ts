import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import { I18nManager } from "react-native";
import { getLocales } from "expo-localization";

import ar from "./ar";
import en from "./en";

export type Lang = "en" | "ar";

export function deviceLanguage(): Lang {
  try {
    return getLocales()[0]?.languageCode === "ar" ? "ar" : "en";
  } catch {
    return "en";
  }
}

i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, ar: { translation: ar } },
  lng: deviceLanguage(),
  fallbackLng: "en",
  interpolation: { escapeValue: false },
});

/** Switch language. RTL layout direction takes effect after the app restarts (React Native limitation). */
export function applyLanguage(lang: Lang): boolean {
  i18n.changeLanguage(lang);
  const rtl = lang === "ar";
  I18nManager.allowRTL(rtl);
  if (I18nManager.isRTL !== rtl) {
    I18nManager.forceRTL(rtl);
    return true; // restart needed
  }
  return false;
}

export default i18n;
