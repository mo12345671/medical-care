import { MaterialCommunityIcons } from "@expo/vector-icons";
import type { ComponentProps, ReactNode } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useTranslation } from "react-i18next";

import type { Severity } from "../api/types";
import { colors, severityStyle, spacing } from "./theme";

type IconName = ComponentProps<typeof MaterialCommunityIcons>["name"];

export function Card({ children, testID }: { children: ReactNode; testID?: string }) {
  return <View style={s.card} testID={testID}>{children}</View>;
}

export function SeverityBadge({ severity, large }: { severity: Severity; large?: boolean }) {
  const { t } = useTranslation();
  const st = severityStyle[severity];
  return (
    <View style={[s.badge, { backgroundColor: st.bg, borderColor: st.color }, large && s.badgeLarge]}
          accessibilityRole="text" accessibilityLabel={t(`severity.${severity}`)} testID={`severity-${severity}`}>
      <MaterialCommunityIcons name={st.icon} size={large ? 28 : 18} color={st.color} />
      <Text style={[s.badgeText, { color: st.color }, large && { fontSize: 20 }]}>{t(`severity.${severity}`)}</Text>
    </View>
  );
}

export type BannerKind = "offline" | "sensor" | "noData" | "disconnected" | "info";
const bannerStyle: Record<BannerKind, { color: string; bg: string; icon: IconName }> = {
  offline: { color: colors.offline, bg: colors.offlineBg, icon: "wifi-off" },
  sensor: { color: colors.warning, bg: colors.warningBg, icon: "sine-wave" },
  noData: { color: colors.warning, bg: colors.warningBg, icon: "timer-sand" },
  disconnected: { color: colors.offline, bg: colors.offlineBg, icon: "lan-disconnect" },
  info: { color: colors.info, bg: colors.infoBg, icon: "information" },
};

export function Banner({ kind, text }: { kind: BannerKind; text: string }) {
  const st = bannerStyle[kind];
  return (
    <View style={[s.banner, { backgroundColor: st.bg, borderColor: st.color }]} accessibilityRole="alert" testID={`banner-${kind}`}>
      <MaterialCommunityIcons name={st.icon} size={20} color={st.color} />
      <Text style={[s.bannerText, { color: st.color }]}>{text}</Text>
    </View>
  );
}

export function ValueTile({ label, value, unit, icon, dim }: { label: string; value: string; unit: string; icon: IconName; dim?: boolean }) {
  return (
    <View style={s.tile}>
      <View style={s.row}>
        <MaterialCommunityIcons name={icon} size={18} color={colors.muted} />
        <Text style={s.muted}> {label}</Text>
      </View>
      <Text style={[s.value, dim && { color: colors.muted }]}>{value}<Text style={s.unit}> {unit}</Text></Text>
    </View>
  );
}

export function Button({ title, onPress, kind = "primary", testID, disabled }: { title: string; onPress: () => void; kind?: "primary" | "secondary" | "danger"; testID?: string; disabled?: boolean }) {
  const bg = kind === "primary" ? colors.primary : kind === "danger" ? colors.critical : colors.card;
  const fg = kind === "secondary" ? colors.primary : "#fff";
  return (
    <Pressable onPress={onPress} disabled={disabled} testID={testID} accessibilityRole="button"
               style={({ pressed }) => [s.button, { backgroundColor: bg, opacity: pressed || disabled ? 0.6 : 1, borderColor: colors.primary }]}>
      <Text style={[s.buttonText, { color: fg }]}>{title}</Text>
    </Pressable>
  );
}

export function Chip({ label, active, onPress }: { label: string; active: boolean; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: active }}
               style={[s.chip, active && { backgroundColor: colors.primary, borderColor: colors.primary }]}>
      <Text style={{ color: active ? "#fff" : colors.text }}>{label}</Text>
    </Pressable>
  );
}

export function SectionTitle({ children }: { children: ReactNode }) {
  return <Text style={s.section}>{children}</Text>;
}

export const s = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing(4), gap: spacing(3) },
  card: { backgroundColor: colors.card, borderRadius: 12, padding: spacing(4), borderWidth: 1, borderColor: colors.border, gap: spacing(2) },
  row: { flexDirection: "row", alignItems: "center" },
  between: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  muted: { color: colors.muted },
  text: { color: colors.text, fontSize: 15, lineHeight: 22, textAlign: "auto" },
  h1: { fontSize: 22, fontWeight: "700", color: colors.text },
  badge: { flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: 10, paddingVertical: 4, borderRadius: 999, borderWidth: 1.5, alignSelf: "flex-start" },
  badgeLarge: { paddingHorizontal: 14, paddingVertical: 8 },
  badgeText: { fontWeight: "700" },
  banner: { flexDirection: "row", alignItems: "center", gap: 8, padding: spacing(3), borderRadius: 10, borderWidth: 1 },
  bannerText: { flex: 1, fontWeight: "600" },
  tile: { flex: 1, backgroundColor: colors.card, borderRadius: 12, padding: spacing(4), borderWidth: 1, borderColor: colors.border },
  value: { fontSize: 32, fontWeight: "700", color: colors.text, marginTop: 4 },
  unit: { fontSize: 14, fontWeight: "400", color: colors.muted },
  button: { paddingVertical: 12, paddingHorizontal: 16, borderRadius: 10, alignItems: "center", borderWidth: 1 },
  buttonText: { fontWeight: "700", fontSize: 15 },
  chip: { paddingVertical: 6, paddingHorizontal: 12, borderRadius: 999, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.card },
  section: { fontSize: 13, fontWeight: "700", color: colors.muted, textTransform: "uppercase", marginTop: spacing(2) },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: 10, padding: 12, backgroundColor: colors.card, color: colors.text, textAlign: "auto" },
});
