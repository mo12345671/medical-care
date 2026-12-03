import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "expo-router";
import { useState } from "react";
import { ScrollView, Text, View } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../api";
import { applyLanguage, type Lang } from "../i18n";
import { useApp } from "../store/app";
import { Banner, Button, Card, Chip, SectionTitle, s } from "../ui/components";

export default function Settings() {
  const { t, i18n } = useTranslation();
  const router = useRouter();
  const qc = useQueryClient();
  const setLanguage = useApp((st) => st.setLanguage);
  const setToken = useApp((st) => st.setToken);
  const demo = useApp((st) => st.demo);
  const serverUrl = useApp((st) => st.serverUrl);
  const info = useQuery({ queryKey: ["system"], queryFn: () => getApi().systemInfo() });
  const [restart, setRestart] = useState(false);
  const lang = (i18n.language === "ar" ? "ar" : "en") as Lang;
  const onOff = (v: boolean | undefined) => (v ? t("settings.on") : t("settings.off"));

  async function choose(l: Lang) {
    await setLanguage(l);
    setRestart(applyLanguage(l));
  }

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content} testID="settings">
      <SectionTitle>{t("settings.language")}</SectionTitle>
      <View style={[s.row, { gap: 8 }]}>
        <Chip label={t("settings.english")} active={lang === "en"} onPress={() => choose("en")} />
        <Chip label={t("settings.arabic")} active={lang === "ar"} onPress={() => choose("ar")} />
      </View>
      {restart && <Banner kind="info" text="Restart the app to apply the layout direction. / أعد تشغيل التطبيق لتطبيق اتجاه الكتابة." />}

      <SectionTitle>{t("settings.system")}</SectionTitle>
      <Card testID="system-status">
        {info.data && !info.data.thresholds_clinically_reviewed && <Banner kind="sensor" text={t("banner.notReviewed")} />}
        <Text style={s.text}>{t("settings.thresholds")}: {t("settings.reviewed")} = {info.data?.thresholds_clinically_reviewed ? "✓" : "✗"}</Text>
        <Text style={s.text}>{t("settings.ml")}: {onOff(info.data?.ml_available)}</Text>
        <Text style={s.text}>{t("settings.llm")}: {onOff(info.data?.llm_enabled)}</Text>
        <Text style={s.text}>{t("settings.push")}: {onOff(info.data?.push_enabled)}</Text>
        <Text style={s.text}>MQTT: {onOff(info.data?.mqtt_connected)}</Text>
        <Text style={s.muted}>{demo ? t("settings.mock") : `${t("settings.server")}: ${serverUrl}`}</Text>
        <Text style={s.muted}>{t("settings.changeServer")}</Text>
        <Text style={s.muted}>{t("insights.skinNote")}</Text>
      </Card>

      <SectionTitle>{t("settings.disclaimer")}</SectionTitle>
      <Card><Text style={s.text}>{t("disclaimer.body")}</Text></Card>
      <Button kind="secondary" title={t("settings.disclaimer")} onPress={() => router.push("/disclaimer")} />
      <Button kind="danger" title={t("settings.logout")} onPress={async () => { qc.clear(); await setToken(null); }} testID="logout" />
    </ScrollView>
  );
}
