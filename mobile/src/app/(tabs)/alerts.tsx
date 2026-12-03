import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { FlatList, Text, View } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../../api";
import type { Alert, AlertState } from "../../api/types";
import { useLive } from "../../live/useLive";
import { useBaby } from "../../lib/useBaby";
import { Banner, Button, Card, Chip, SeverityBadge, s } from "../../ui/components";

export default function Alerts() {
  const { t } = useTranslation();
  const { baby } = useBaby();
  useLive(baby?.id ?? null);  // keeps the list live
  const qc = useQueryClient();
  const [filter, setFilter] = useState<AlertState | "all">("open");
  const q = useQuery({ queryKey: ["alerts", baby?.id], queryFn: () => getApi().alerts(baby!.id), enabled: !!baby });
  const act = useMutation({
    mutationFn: ({ id, kind }: { id: number; kind: "ack" | "resolve" }) => kind === "ack" ? getApi().acknowledge(id) : getApi().resolve(id),
    onSuccess: (a) => qc.setQueryData<Alert[]>(["alerts", baby?.id], (old) => (old ?? []).map((x) => (x.id === a.id ? a : x))),
  });
  const items = (q.data ?? []).filter((a) => filter === "all" || a.state === filter);
  return (
    <View style={s.screen} testID="alerts">
      <View style={[s.row, { gap: 8, padding: 16, flexWrap: "wrap" }]}>
        {(["open", "acknowledged", "resolved", "all"] as const).map((f) =>
          <Chip key={f} label={f === "all" ? "∗" : t(`alerts.${f}`)} active={filter === f} onPress={() => setFilter(f)} />)}
      </View>
      <FlatList data={items} keyExtractor={(a) => String(a.id)} contentContainerStyle={[s.content, { paddingTop: 0 }]}
                ListEmptyComponent={<Text style={s.muted}>{t("alerts.empty")}</Text>}
                renderItem={({ item }) => <AlertCard a={item} onAck={() => act.mutate({ id: item.id, kind: "ack" })}
                                                     onResolve={() => act.mutate({ id: item.id, kind: "resolve" })} />} />
    </View>
  );
}

function AlertCard({ a, onAck, onResolve }: { a: Alert; onAck: () => void; onResolve: () => void }) {
  const { t, i18n } = useTranslation();
  const ar = i18n.language === "ar";
  return (
    <Card testID={`alert-${a.id}`}>
      <View style={s.between}>
        {a.category === "health" ? <SeverityBadge severity={a.severity} /> : <Text style={s.muted}>{a.category === "sensor" ? t("quality.invalid") : t("devices.offline")}</Text>}
        <Text style={s.muted}>{t(`alerts.${a.state}`)}</Text>
      </View>
      <Text style={s.h1}>{a.title}</Text>
      <Text style={s.muted}>
        {new Date(a.created_at).toLocaleString()} · {a.temperature_c?.toFixed(1) ?? "--"} °C · {a.heart_rate_bpm ?? "--"} bpm
      </Text>
      <Text style={s.text}>{ar ? a.message_ar : a.message_en}</Text>
      {a.severity === "critical" && a.state !== "resolved" && <Banner kind="sensor" text={t("alerts.emergency")} />}
      {a.escalation_count > 0 && <Text style={s.muted}>{t("alerts.escalated", { n: a.escalation_count })}</Text>}
      <View style={[s.row, { gap: 8 }]}>
        {a.state === "open" && <View style={{ flex: 1 }}><Button title={t("alerts.ack")} onPress={onAck} testID={`ack-${a.id}`} /></View>}
        {a.state !== "resolved" && <View style={{ flex: 1 }}><Button kind="secondary" title={t("alerts.resolve")} onPress={onResolve} /></View>}
      </View>
    </Card>
  );
}
