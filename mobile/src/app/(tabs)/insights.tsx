import { useQuery } from "@tanstack/react-query";
import { ScrollView, Text, View } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../../api";
import { useLive } from "../../live/useLive";
import { useBaby } from "../../lib/useBaby";
import { Banner, Card, SectionTitle, SeverityBadge, s } from "../../ui/components";

export default function Insights() {
  const { t, i18n } = useTranslation();
  const ar = i18n.language === "ar";
  const { baby } = useBaby();
  const live = useLive(baby?.id ?? null);
  const start = new Date(Date.now() - 6 * 3600_000).toISOString();
  const hist = useQuery({ queryKey: ["analyses", baby?.id], queryFn: () => getApi().analyses(baby!.id, start), enabled: !!baby });
  const a = live.data?.analysis;
  const findings = (hist.data ?? []).filter((x) => x.severity !== "normal" || x.quality === "invalid").slice(0, 15);

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content} testID="insights">
      <Banner kind="info" text={t("banner.notReviewed")} />
      {!a ? <Text style={s.muted}>{t("insights.none")}</Text> : (
        <Card>
          <View style={s.between}><Text style={s.h1}>{t("insights.title")}</Text><SeverityBadge severity={a.severity} /></View>
          <SectionTitle>{t("insights.explanation")}</SectionTitle>
          <Text style={s.text} testID="explanation">{ar ? a.explanation_ar : a.explanation_en}</Text>
          {a.recommendations.length > 0 && <>
            <SectionTitle>{t("insights.recs")}</SectionTitle>
            {a.recommendations.map((r, i) => <Text key={i} style={s.text}>• {ar ? r.ar : r.en}</Text>)}
          </>}
          <SectionTitle>{t("insights.rules")}</SectionTitle>
          <Text style={s.text}>{a.rule_ids.length ? a.rule_ids.join(", ") : "—"} ({a.rule_group})</Text>
          <SectionTitle>{t("insights.trend")}</SectionTitle>
          <Text style={s.text}>
            {t("home.temp")}: {fmt(a.trend.temp_change_10min, "°C")} · {t("home.hr")}: {fmt(a.trend.hr_change_10min, "bpm")}
          </Text>
          <SectionTitle>{t("insights.ml")}</SectionTitle>
          <Text style={s.text}>{!a.ml_available ? t("insights.mlOff") : a.ml_flagged ? t("insights.mlFlag") : t("insights.mlOk")}</Text>
          <SectionTitle>{t("insights.source")}</SectionTitle>
          <Text style={s.muted}>{a.explanation_source === "llm" ? t("insights.llm") : t("insights.template")}</Text>
          <Text style={s.muted}>{t("insights.skinNote")}</Text>
        </Card>
      )}
      <SectionTitle>{t("insights.history")}</SectionTitle>
      {findings.length === 0 && <Text style={s.muted}>{t("insights.none")}</Text>}
      {findings.map((f) => (
        <Card key={f.id}>
          <View style={s.between}>
            {f.quality === "invalid" ? <Text style={s.muted}>{t("quality.invalid")}</Text> : <SeverityBadge severity={f.severity} />}
            <Text style={s.muted}>{new Date(f.ts).toLocaleTimeString()}</Text>
          </View>
          <Text style={s.text} numberOfLines={3}>{ar ? f.explanation_ar : f.explanation_en}</Text>
        </Card>
      ))}
    </ScrollView>
  );
}

function fmt(v: number | null | undefined, unit: string) {
  if (v === null || v === undefined) return "--";
  return `${v > 0 ? "+" : ""}${v} ${unit}`;
}
