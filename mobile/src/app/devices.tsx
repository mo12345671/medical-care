import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ScrollView, Text, TextInput, View } from "react-native";
import { useTranslation } from "react-i18next";

import { getApi } from "../api";
import type { Device } from "../api/types";
import { useBaby } from "../lib/useBaby";
import { Banner, Button, Card, s } from "../ui/components";
import { colors } from "../ui/theme";

export default function Devices() {
  const { t } = useTranslation();
  const { baby, babies } = useBaby();
  const qc = useQueryClient();
  const devices = useQuery({ queryKey: ["devices"], queryFn: () => getApi().devices(), refetchInterval: 15_000 });
  const [id, setId] = useState("");
  const [label, setLabel] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ["devices"] });
  const add = useMutation({
    mutationFn: () => getApi().addDevice(id.trim(), baby!.id, label.trim()),
    onSuccess: () => { setId(""); setLabel(""); setMsg(null); void refresh(); },
    onError: (e) => setMsg((e as Error).message),
  });
  const nameOf = (bid: number | null) => babies.find((b) => b.id === bid)?.name ?? "—";

  return (
    <ScrollView style={s.screen} contentContainerStyle={s.content} testID="devices">
      {(devices.data ?? []).map((d) => <DeviceCard key={d.id} d={d} babyName={nameOf(d.baby_id)} onChange={refresh} />)}
      {baby && (
        <Card>
          <Text style={s.h1}>{t("devices.add")}</Text>
          <Text style={s.muted}>{t("devices.deviceId")}</Text>
          <TextInput style={s.input} value={id} onChangeText={setId} autoCapitalize="none" placeholder="device01" testID="device-id" />
          <Text style={s.muted}>{t("devices.label")}</Text>
          <TextInput style={s.input} value={label} onChangeText={setLabel} />
          {msg && <Banner kind="sensor" text={msg} />}
          <Button title={`${t("devices.add")} → ${baby.name}`} onPress={() => add.mutate()} disabled={!id.trim() || add.isPending} />
        </Card>
      )}
    </ScrollView>
  );
}

function DeviceCard({ d, babyName, onChange }: { d: Device; babyName: string; onChange: () => void }) {
  const { t } = useTranslation();
  const [interval, setIntervalText] = useState(String(d.interval_s));
  const [note, setNote] = useState<string | null>(null);
  return (
    <Card testID={`device-${d.id}`}>
      <View style={s.between}>
        <Text style={s.h1}>{d.label || d.id}</Text>
        <Text style={{ color: d.online ? colors.normal : colors.offline, fontWeight: "700" }}>
          {d.online ? "● " + t("devices.online") : "○ " + t("devices.offline")}
        </Text>
      </View>
      <Text style={s.muted}>{d.id} · {babyName}</Text>
      <Text style={s.muted}>{t("devices.lastSeen")}: {d.last_seen_at ? new Date(d.last_seen_at).toLocaleString() : "—"} · {t("devices.fw")}: {d.fw_version ?? "—"}</Text>
      <View style={[s.row, { gap: 8 }]}>
        <Text style={s.muted}>{t("devices.interval")}</Text>
        <TextInput style={[s.input, { width: 70 }]} value={interval} onChangeText={setIntervalText} keyboardType="numeric" />
        <Button kind="secondary" title={t("devices.setInterval")}
                onPress={async () => { const r = await getApi().setInterval(d.id, Number(interval)); setNote(r.sent ? "✓" : t("devices.offline")); }} />
      </View>
      {note && <Text style={s.muted}>{note}</Text>}
      <Button kind="danger" title={t("devices.unlink")} onPress={async () => { await getApi().unlinkDevice(d.id); onChange(); }} />
    </Card>
  );
}
