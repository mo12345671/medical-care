import { MaterialCommunityIcons } from "@expo/vector-icons";
import { useQuery } from "@tanstack/react-query";
import { Tabs } from "expo-router";
import type { ColorValue } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../../api";
import { useBaby } from "../../lib/useBaby";
import { colors } from "../../ui/theme";

export default function TabsLayout() {
  const { t } = useTranslation();
  const { baby } = useBaby();
  const alerts = useQuery({ queryKey: ["alerts", baby?.id], queryFn: () => getApi().alerts(baby!.id), enabled: !!baby });
  const open = (alerts.data ?? []).filter((a) => a.state === "open").length;
  const icon = (name: React.ComponentProps<typeof MaterialCommunityIcons>["name"]) =>
    ({ color, size }: { color: ColorValue; size: number }) => <MaterialCommunityIcons name={name} color={color as string} size={size} />;
  return (
    <Tabs screenOptions={{ tabBarActiveTintColor: colors.primary, headerTitle: baby ? `${t("appName")} · ${baby.name}` : t("appName") }}>
      <Tabs.Screen name="index" options={{ title: t("tabs.home"), tabBarIcon: icon("home-heart") }} />
      <Tabs.Screen name="live" options={{ title: t("tabs.live"), tabBarIcon: icon("chart-line") }} />
      <Tabs.Screen name="insights" options={{ title: t("tabs.insights"), tabBarIcon: icon("lightbulb-on-outline") }} />
      <Tabs.Screen name="alerts" options={{ title: t("tabs.alerts"), tabBarIcon: icon("bell-ring"), tabBarBadge: open || undefined }} />
      <Tabs.Screen name="more" options={{ title: t("tabs.more"), tabBarIcon: icon("dots-horizontal") }} />
    </Tabs>
  );
}
