import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { ScrollView, Text, View } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../../api";
import type { Reading } from "../../api/types";
import { useLive } from "../../live/useLive";
import { useBaby } from "../../lib/useBaby";
import { Card, Chip, s } from "../../ui/components";
import { LineChart } from "../../ui/LineChart";
import { StatusBanners } from "../../ui/StatusBanners";
import { colors } from "../../ui/theme";

const RANGES = { r10m: 10, r1h: 60, r6h: 360, r24h: 1440 } as const;
type RangeKey = keyof typeof RANGES;

export default function Live() {
  const { t } = useTranslation();
  const { baby } = useBaby();
  const live = useLive(baby?.id ?? null);
  const [range, setRange] = useState<RangeKey>("r10m");
  const start = useMemo(() => new Date(Date.now() - RANGES[range] * 60000).toISOString(), [range]);
  const history = useQuery({ queryKey: ["readings", baby?.id, range], queryFn: () => getApi().readings(baby!.id, start), enabled: !!baby });
  const liveRows = useQuery<Reading[]>({ queryKey: ["readings-live", baby?.id], queryFn: async () => [], enabled: false, initialData: [] });

  const rows = useMemo(() => {
    const byId = new Map<number, Reading>();
    for (const r of [...(history.data ?? []), ...(liveRows.data ?? [])]) if (r.ts >= start) byId.set(r.id, r);
    return [...byId.values()].sort((a, b) => a.ts.localeCompare(b.ts));
  }, [history.data, liveRows.data, start]);
  const temp = rows.map((r) => ({ t: Date.parse(r.ts), v: r.temp_status === "invalid" ? null : r.temperature_c }));
  const hr = rows.map((r) => ({ t: Date.parse(r.ts), v: r.hr_status === "invalid" ? null : r.heart_rate_bpm }));
  const last = rows[rows.length - 1];

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content} testID="live">
      <StatusBanners {...live} />
      <View style={[s.row, { gap: 8, flexWrap: "wrap" }]}>
        {(Object.keys(RANGES) as RangeKey[]).map((k) => <Chip key={k} label={t(`live.${k}`)} active={k === range} onPress={() => setRange(k)} />)}
      </View>
      {rows.length === 0 && <Text style={s.muted}>{t("live.empty")}</Text>}
      <Card>
        <View style={s.between}><Text style={s.text}>{t("live.temp")}</Text><Text style={s.h1}>{last?.temperature_c?.toFixed(1) ?? "--"}</Text></View>
        <LineChart data={temp} color={colors.critical} testID="chart-temp" />
        <Text style={s.muted}>{t("insights.skinNote")}</Text>
      </Card>
      <Card>
        <View style={s.between}><Text style={s.text}>{t("live.hr")}</Text><Text style={s.h1}>{last?.heart_rate_bpm ?? "--"}</Text></View>
        <LineChart data={hr} color={colors.primary} digits={0} testID="chart-hr" />
        {last && <Text style={s.muted}>{t("live.signal")}: {Math.round(last.hr_signal_quality * 100)}% · {t(`quality.${last.hr_status}`)}</Text>}
      </Card>
    </ScrollView>
  );
}
