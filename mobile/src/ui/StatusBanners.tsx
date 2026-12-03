import { View } from "react-native";
import { useTranslation } from "react-i18next";

import { Banner } from "./components";

export function StatusBanners({ connected, deviceOffline, sensorProblem, stale, minutesSince }:
  { connected: boolean; deviceOffline: boolean; sensorProblem: boolean; stale: boolean; minutesSince: number | null }) {
  const { t } = useTranslation();
  return (
    <View style={{ gap: 8 }}>
      {!connected && <Banner kind="disconnected" text={t("banner.disconnected")} />}
      {deviceOffline && <Banner kind="offline" text={t("banner.offline")} />}
      {sensorProblem && <Banner kind="sensor" text={t("banner.sensor")} />}
      {stale && minutesSince !== null && <Banner kind="noData" text={t("banner.noData", { minutes: minutesSince })} />}
    </View>
  );
}
