import { existsSync } from "fs";
import type { ExpoConfig } from "expo/config";

const googleServices = process.env.GOOGLE_SERVICES_JSON ?? "./google-services.json";

// Backend URL is fixed at build time (EXPO_PUBLIC_API_URL). No MQTT or API secrets live in the app.
const config: ExpoConfig = {
  name: "Neonatal Monitor",
  slug: "neonatal-monitor",
  scheme: "neonatalmonitor",
  version: "0.2.0",
  orientation: "portrait",
  icon: "./assets/icon.png",
  userInterfaceStyle: "light",
  android: {
    package: "com.example.neonatalmonitor",
    adaptiveIcon: {
      backgroundColor: "#E6F4FE",
      foregroundImage: "./assets/android-icon-foreground.png",
      backgroundImage: "./assets/android-icon-background.png",
      monochromeImage: "./assets/android-icon-monochrome.png",
    },
    // Put the file from your Firebase project here (gitignored). Needed for FCM push in a development build.
    ...(existsSync(googleServices) ? { googleServicesFile: googleServices } : {}),
    predictiveBackGestureEnabled: false,
  },
  plugins: [
    "expo-router",
    "expo-secure-store",
    ["expo-localization", { supportsRTL: true, forcesRTL: false, supportedLocales: ["en", "ar"] }],
    ["expo-notifications", { color: "#D55E00", defaultChannel: "alerts" }],
  ],
  experiments: { typedRoutes: false },
  extra: {
    apiUrl: process.env.EXPO_PUBLIC_API_URL ?? "http://10.0.2.2:8000",
    mock: process.env.EXPO_PUBLIC_MOCK === "1",
  },
};

export default config;
