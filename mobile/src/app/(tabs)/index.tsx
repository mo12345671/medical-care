import { useQuery } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { ActivityIndicator, RefreshControl, ScrollView, Text, View } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../../api";
import { useLive } from "../../live/useLive";
import { useBaby } from "../../lib/useBaby";
import { Banner, Button, Card, SeverityBadge, ValueTile, s } from "../../ui/components";
import { StatusBanners } from "../../ui/StatusBanners";

export default function Home() {
  const { t, i18n } = useTranslation();
  const router = useRouter();
  const { baby, query } = useBaby();
  const live = useLive(baby?.id ?? null);
  const alerts = useQuery({ queryKey: ["alerts", baby?.id], queryFn: () => getApi().alerts(baby!.id), enabled: !!baby });
  const info = useQuery({ queryKey: ["system"], queryFn: () => getApi().systemInfo() });

  if (query.isLoading) return <ActivityIndicator style={{ marginTop: 40 }} />;
  if (!baby) return <View style={s.content}><Banner kind="info" text={t("home.noBaby")} /><Button title={t("profile.add")} onPress={() => router.push("/profile")} /></View>;

  const r = live.data?.reading;
  const a = live.data?.analysis;
  const open = (alerts.data ?? []).filter((x) => x.state === "open");
  const ar = i18n.language === "ar";
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content} testID="home"
                refreshControl={<RefreshControl refreshing={live.isFetching} onRefresh={() => { void live.refetch(); }} />}>
      <StatusBanners {...live} />
      {info.data && !info.data.thresholds_clinically_reviewed && <Banner kind="info" text={t("banner.notReviewed")} />}
      <Card>
        <View style={s.between}>
          <Text style={s.h1}>{baby.name}</Text>
          <SeverityBadge severity={a?.quality === "invalid" ? "normal" : a?.severity ?? "normal"} large />
        </View>
        <Text style={s.muted}>{t("profile.age")}: {baby.age_days} {t("profile.days")} · {baby.preterm ? t("profile.preterm") : t("profile.term")}</Text>
        {a && <Text style={s.text}>{ar ? a.explanation_ar : a.explanation_en}</Text>}
      </Card>
      <View style={[s.row, { gap: 12 }]}>
        <ValueTile label={t("home.temp")} icon="thermometer" unit="°C" dim={r?.temp_status === "invalid"}
                   value={r?.temperature_c != null && r.temp_status !== "invalid" ? r.temperature_c.toFixed(1) : "--"} />
        <ValueTile label={t("home.hr")} icon="heart-pulse" unit="bpm" dim={r?.hr_status === "invalid"}
                   value={r?.heart_rate_bpm != null && r.hr_status !== "invalid" ? String(r.heart_rate_bpm) : "--"} />
      </View>
      {r && <Text style={s.muted} testID="last-update">{t("home.lastUpdate")}: {new Date(r.ts).toLocaleTimeString()} · {t(`quality.${r.quality}`)}</Text>}
      {open.length > 0 && (
        <Card>
          <Text style={s.h1}>{t("home.openAlerts")} ({open.length})</Text>
          {open.slice(0, 3).map((x) => (
            <View key={x.id} style={[s.row, { gap: 8 }]}><SeverityBadge severity={x.severity} /><Text style={s.text}>{x.title}</Text></View>
          ))}
          <Button kind="secondary" title={t("tabs.alerts")} onPress={() => router.push("/(tabs)/alerts")} />
        </Card>
      )}
      <Button title={t("home.seeLive")} onPress={() => router.push("/(tabs)/live")} />
    </ScrollView>
  );
}
