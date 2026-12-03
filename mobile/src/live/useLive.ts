import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { getApi } from "../api";
import type { Alert, Analysis, Device, Latest, Reading } from "../api/types";
import { STALE_AFTER_MS } from "../config";
import { useApp } from "../store/app";

/** Latest state for one baby: REST snapshot first, then kept fresh by the WebSocket stream. */
export function useLive(babyId: number | null) {
  const token = useApp((st) => st.token);
  const qc = useQueryClient();
  const [connected, setConnected] = useState(false);
  const [now, setNow] = useState(Date.now());
  const latest = useQuery({ queryKey: ["latest", babyId], queryFn: () => getApi().latest(babyId!), enabled: babyId !== null, refetchInterval: 60_000 });

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 15_000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (babyId === null || !token) return;
    return getApi().subscribe(babyId, token, (e) => {
      if (e.event === "reading") {
        qc.setQueryData<Latest>(["latest", babyId], (old) => old && ({ ...old, reading: e.data as Reading,
          devices: old.devices.map((d) => d.id === (e.data as Reading).device_id ? { ...d, online: true, last_seen_at: e.data.ts } : d) }));
        qc.setQueryData<Reading[]>(["readings-live", babyId], (old) => [...(old ?? []), e.data as Reading].slice(-720));
      } else if (e.event === "analysis" || e.event === "analysis_explained") {
        qc.setQueryData<Latest>(["latest", babyId], (old) => old && ({ ...old, analysis: e.data as Analysis }));
        qc.invalidateQueries({ queryKey: ["analyses", babyId] });
      } else if (e.event === "alert") {
        qc.setQueryData<Alert[]>(["alerts", babyId], (old) => {
          const a = e.data as Alert;
          const rest = (old ?? []).filter((x) => x.id !== a.id);
          return [a, ...rest];
        });
      } else if (e.event === "status") {
        const st = e.data as { device_id: string; online: boolean };
        qc.setQueryData<Latest>(["latest", babyId], (old) => old && ({ ...old, devices: old.devices.map((d: Device) => d.id === st.device_id ? { ...d, online: st.online } : d) }));
      }
    }, setConnected);
  }, [babyId, token, qc]);

  const data = latest.data;
  const lastTs = data?.reading ? Date.parse(data.reading.ts) : null;
  const minutesSince = lastTs ? Math.floor((now - lastTs) / 60000) : null;
  return {
    ...latest,
    connected,
    deviceOffline: !!data && data.devices.length > 0 && data.devices.every((d) => !d.online),
    sensorProblem: data?.reading?.quality === "invalid" || data?.analysis?.quality === "invalid",
    stale: lastTs !== null && now - lastTs > STALE_AFTER_MS,
    minutesSince,
  };
}
