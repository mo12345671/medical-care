import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Stack, useRouter, useSegments } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { ActivityIndicator, View } from "react-native";
import { useTranslation } from "react-i18next";

import "../i18n";
import { applyLanguage, deviceLanguage } from "../i18n";
import { registerForPush } from "../lib/push";
import { useApp } from "../store/app";
import { colors } from "../ui/theme";

function Gate() {
  const { ready, token, disclaimerAccepted, language, hydrate } = useApp();
  const segments = useSegments();
  const router = useRouter();
  const { t } = useTranslation();

  useEffect(() => { void hydrate(); }, [hydrate]);
  useEffect(() => { if (ready) applyLanguage(language ?? deviceLanguage()); }, [ready, language]);
  useEffect(() => {
    if (!ready) return;
    const first = segments[0] as string | undefined;
    if (!disclaimerAccepted && first !== "disclaimer") router.replace("/disclaimer");
    else if (disclaimerAccepted && !token && first !== "login") router.replace("/login");
    else if (disclaimerAccepted && token && (first === "login" || first === "disclaimer" || first === undefined)) router.replace("/(tabs)");
  }, [ready, token, disclaimerAccepted, segments, router]);
  useEffect(() => { if (token) void registerForPush(); }, [token]);

  if (!ready) return <View style={{ flex: 1, justifyContent: "center" }}><ActivityIndicator /></View>;
  return (
    <Stack screenOptions={{ headerStyle: { backgroundColor: colors.card }, contentStyle: { backgroundColor: colors.bg } }}>
      <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
      <Stack.Screen name="login" options={{ headerShown: false }} />
      <Stack.Screen name="disclaimer" options={{ title: t("disclaimer.title"), headerBackVisible: false }} />
      <Stack.Screen name="profile" options={{ title: t("profile.title") }} />
      <Stack.Screen name="devices" options={{ title: t("devices.title") }} />
      <Stack.Screen name="settings" options={{ title: t("settings.title") }} />
    </Stack>
  );
}

export default function RootLayout() {
  const [client] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: 1, staleTime: 10_000 } } }));
  return (
    <QueryClientProvider client={client}>
      <StatusBar style="dark" />
      <Gate />
    </QueryClientProvider>
  );
}
