import { useRouter } from "expo-router";
import { ScrollView, Text } from "react-native";
import { useTranslation } from "react-i18next";

import { useApp } from "../store/app";
import { Banner, Button, Card, s } from "../ui/components";

/** Shown on first launch (and readable again from Settings). */
export default function Disclaimer() {
  const { t } = useTranslation();
  const accepted = useApp((st) => st.disclaimerAccepted);
  const accept = useApp((st) => st.acceptDisclaimer);
  const router = useRouter();
  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content}>
      <Card testID="disclaimer">
        <Text style={s.h1}>{t("disclaimer.title")}</Text>
        <Text style={s.text}>{t("disclaimer.body")}</Text>
      </Card>
      <Banner kind="info" text={t("banner.notReviewed")} />
      {!accepted
        ? <Button title={t("disclaimer.accept")} testID="accept-disclaimer" onPress={async () => { await accept(); router.replace("/login"); }} />
        : <Button title="OK" kind="secondary" onPress={() => router.back()} />}
    </ScrollView>
  );
}
