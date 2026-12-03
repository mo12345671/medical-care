import { MaterialCommunityIcons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { Pressable, ScrollView, Text, View } from "react-native";
import { useTranslation } from "react-i18next";

import { useBaby } from "../../lib/useBaby";
import { Card, Chip, SectionTitle, s } from "../../ui/components";
import { colors } from "../../ui/theme";

export default function More() {
  const { t } = useTranslation();
  const router = useRouter();
  const { baby, babies, setBabyId } = useBaby();
  const links = [
    { to: "/profile", label: t("more.profile"), icon: "baby-face-outline" },
    { to: "/devices", label: t("more.devices"), icon: "access-point" },
    { to: "/settings", label: t("more.settings"), icon: "cog" },
  ] as const;
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content}>
      {babies.length > 1 && <>
        <SectionTitle>{t("more.selectBaby")}</SectionTitle>
        <View style={[s.row, { gap: 8, flexWrap: "wrap" }]}>
          {babies.map((b) => <Chip key={b.id} label={b.name} active={b.id === baby?.id} onPress={() => setBabyId(b.id)} />)}
        </View>
      </>}
      {links.map((l) => (
        <Pressable key={l.to} onPress={() => router.push(l.to)} accessibilityRole="button">
          <Card><View style={[s.row, { gap: 12 }]}>
            <MaterialCommunityIcons name={l.icon} size={22} color={colors.primary} />
            <Text style={s.text}>{l.label}</Text>
          </View></Card>
        </Pressable>
      ))}
    </ScrollView>
  );
}
