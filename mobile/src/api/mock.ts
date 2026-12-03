/**
 * Mock backend so the app runs without a server (EXPO_PUBLIC_MOCK=1) and for tests.
 * Severity here is SCRIPTED per demo scenario (not computed): thresholds live only in the backend's thresholds.yaml.
 */
import type { Alert, Analysis, Api, Baby, Device, LiveEvent, Reading, Severity, SystemInfo } from "./types";

type Scenario = "normal" | "fever" | "sensor";
interface MockBaby { baby: Baby; device: Device; scenario: Scenario; seq: number; readings: Reading[]; analyses: Analysis[] }

const day = (n: number) => new Date(Date.now() - n * 86400000).toISOString().slice(0, 10);
const SCRIPT: Record<Scenario, (i: number) => { t: number | null; hr: number | null; q: number; sev: Severity; ok: boolean }> = {
  normal: (i) => ({ t: 36.5 + 0.05 * Math.sin(i / 9), hr: 138 + Math.round(6 * Math.sin(i / 5)), q: 0.86, sev: "normal", ok: true }),
  fever: (i) => {
    const lvl = Math.min(1, Math.max(0, (i - 20) / 25));
    return { t: 36.5 + 2.0 * lvl, hr: 140 + Math.round(30 * lvl), q: 0.82, sev: lvl > 0.75 ? "critical" : lvl > 0.4 ? "warning" : "normal", ok: true };
  },
  sensor: (i) => (i % 30 > 20 ? { t: null, hr: null, q: 0, sev: "normal", ok: false } : { t: 36.4, hr: 142, q: 0.8, sev: "normal", ok: true }),
};
const TEXT: Record<Severity, { en: string; ar: string }> = {
  normal: { en: "Readings are within the expected range.", ar: "القراءات ضمن المعدل المتوقع." },
  warning: { en: "Attention needed. Skin temperature has stayed above the expected range. Check clothing and room temperature. Temperature is measured on the skin, not the core.",
             ar: "يحتاج إلى انتباه. درجة حرارة الجلد بقيت أعلى من المعدل المتوقع. تحقق من الملابس وحرارة الغرفة. الحرارة تُقاس على الجلد." },
  critical: { en: "Urgent: check your baby now. Skin temperature has stayed well above the expected range. If you are worried, contact emergency services or your doctor now. Do not wait for the app.",
              ar: "عاجل: افحص طفلك الآن. درجة حرارة الجلد بقيت أعلى بكثير من المعدل المتوقع. إذا كنت قلقاً، اتصل بالإسعاف أو بطبيبك الآن. لا تنتظر التطبيق." },
};

export function createMockApi(opts: { intervalMs?: number; autoTick?: boolean } = {}): Api & { tick(): void } {
  let nextId = 1;
  const listeners = new Map<number, Set<(e: LiveEvent) => void>>();
  const alerts: Alert[] = [];
  const mk = (id: number, name: string, age: number, ga: number, scenario: Scenario): MockBaby => ({
    baby: { id, name, birth_date: day(age), gestational_age_weeks: ga, sex: null, birth_weight_g: null, notes: "",
            age_days: age, preterm: ga < 37, rule_group: ga < 37 ? "preterm_0_28" : "term_0_7" },
    device: { id: `device0${id}`, baby_id: id, label: `Monitor ${id}`, fw_version: "mock", online: true,
              last_seen_at: new Date().toISOString(), last_seq: 0, interval_s: 5 },
    scenario, seq: 0, readings: [], analyses: [],
  });
  const babies: MockBaby[] = [mk(1, "Lina", 4, 39, "normal"), mk(2, "Omar", 10, 35, "fever"), mk(3, "Sara", 20, 40, "sensor")];
  const emit = (babyId: number, e: LiveEvent) => listeners.get(babyId)?.forEach((f) => f(e));

  function step(mb: MockBaby, at: Date) {
    const s = SCRIPT[mb.scenario](mb.seq);
    const r: Reading = { id: nextId++, device_id: mb.device.id, baby_id: mb.baby.id, seq: mb.seq++, ts: at.toISOString(),
      temperature_c: s.t === null ? null : Math.round(s.t * 100) / 100, heart_rate_bpm: s.hr, hr_signal_quality: s.q,
      temp_sensor_ok: s.ok, hr_sensor_ok: s.ok, quality: s.ok ? "valid" : "invalid", temp_status: s.ok ? "valid" : "invalid",
      hr_status: s.ok ? "valid" : "invalid", gap_before: 0 };
    const txt = s.ok ? TEXT[s.sev] : { en: "The sensor reading is not reliable. Check that the sensor is attached properly.",
                                         ar: "قراءة الحساس غير موثوقة. تأكد أن الحساس مثبت جيداً." };
    const a: Analysis = { id: nextId++, reading_id: r.id, baby_id: mb.baby.id, ts: r.ts, quality: r.quality,
      quality_issues: s.ok ? [] : ["temp_sensor_fault", "hr_sensor_fault"], severity: s.sev,
      rule_ids: s.sev === "critical" ? ["TEMP_HIGH_CRIT"] : s.sev === "warning" ? ["TEMP_HIGH_WARN"] : [],
      rule_group: mb.baby.rule_group, ml_available: true, ml_score: s.sev === "normal" ? 0.1 : 0.8, ml_flagged: s.sev !== "normal",
      ml_raised: false, trend: { temp_change_10min: mb.scenario === "fever" ? 0.6 : 0.0, hr_change_10min: 0 },
      recommendations: s.sev === "normal" ? [] : [{ en: "Check that your baby is not over-wrapped and the room is not too hot.", ar: "تأكد أن طفلك غير ملفوف بأغطية كثيرة وأن الغرفة ليست حارة جداً." }],
      explanation_en: txt.en, explanation_ar: txt.ar, explanation_source: "template" };
    mb.readings.push(r); mb.analyses.push(a);
    if (mb.readings.length > 2000) { mb.readings.shift(); mb.analyses.shift(); }
    mb.device.last_seen_at = r.ts; mb.device.last_seq = r.seq;
    emit(mb.baby.id, { event: "reading", baby_id: mb.baby.id, data: r });
    emit(mb.baby.id, { event: "analysis", baby_id: mb.baby.id, data: a });
    if (s.sev !== "normal") {
      const open = alerts.find((x) => x.baby_id === mb.baby.id && x.state !== "resolved" && x.category === "health");
      if (!open || (open.severity === "warning" && s.sev === "critical")) {
        const al: Alert = open ?? { id: nextId++, baby_id: mb.baby.id, device_id: mb.device.id, category: "health",
          severity: s.sev, state: "open", title: "High skin temperature", rule_ids: a.rule_ids, temperature_c: r.temperature_c,
          heart_rate_bpm: r.heart_rate_bpm, message_en: txt.en, message_ar: txt.ar, recommendation_en: a.recommendations[0]?.en ?? "",
          recommendation_ar: a.recommendations[0]?.ar ?? "", created_at: r.ts, last_seen_at: r.ts, acknowledged_at: null,
          resolved_at: null, escalation_count: 0 };
        Object.assign(al, { severity: s.sev, state: "open", message_en: txt.en, message_ar: txt.ar });
        if (!open) alerts.unshift(al);
        emit(mb.baby.id, { event: "alert", baby_id: mb.baby.id, data: { ...al } });
      }
    }
  }
  // 10 minutes of history so charts are not empty
  const start = Date.now() - 600_000;
  for (let i = 0; i < 120; i++) babies.forEach((mb) => step(mb, new Date(start + i * 5000)));

  const fever = babies.find((b) => b.scenario === "fever");
  if (fever) fever.seq = 0; // fever story restarts on launch so the demo shows warning -> critical
  const tick = () => babies.forEach((mb) => step(mb, new Date()));
  if (opts.autoTick !== false) setInterval(tick, opts.intervalMs ?? 2000);
  const find = (id: number) => { const b = babies.find((x) => x.baby.id === id); if (!b) throw new Error("not found"); return b; };
  const info: SystemInfo = { thresholds_clinically_reviewed: false, thresholds_warning: "Thresholds not clinically reviewed",
    skin_temperature_note: "Temperature is measured on the skin, not the core.", ml_available: true, llm_enabled: false,
    push_enabled: false, mqtt_connected: true,
    disclaimer: { en: "This app supports monitoring at home. It does not replace medical care or a certified medical device.",
                  ar: "هذا التطبيق يساعد في المراقبة المنزلية ولا يغني عن الرعاية الطبية أو جهاز طبي معتمد." } };
  const setAlert = (id: number, patch: Partial<Alert>) => {
    const a = alerts.find((x) => x.id === id); if (!a) throw new Error("not found");
    Object.assign(a, patch); if (a.baby_id) emit(a.baby_id, { event: "alert", baby_id: a.baby_id, data: { ...a } }); return Promise.resolve({ ...a });
  };

  return {
    tick,
    login: async (email, password) => { if (!email || password.length < 4) throw new Error("wrong email or password"); return "mock-token"; },
    register: async () => "mock-token",
    babies: async () => babies.map((b) => b.baby),
    createBaby: async (b) => { const mb = mk(babies.length + 1, b.name, 0, b.gestational_age_weeks, "normal"); mb.baby.birth_date = b.birth_date; babies.push(mb); return mb.baby; },
    updateBaby: async (id, b) => Object.assign(find(id).baby, b),
    latest: async (id) => { const b = find(id); return { reading: b.readings.at(-1) ?? null, analysis: b.analyses.at(-1) ?? null, devices: [b.device] }; },
    readings: async (id, startIso) => find(id).readings.filter((r) => r.ts >= startIso),
    analyses: async (id, startIso) => find(id).analyses.filter((a) => a.ts >= startIso).slice().reverse(),
    alerts: async (id, state) => alerts.filter((a) => a.baby_id === id && (!state || state.split(",").includes(a.state))).map((a) => ({ ...a })),
    acknowledge: (id) => setAlert(id, { state: "acknowledged", acknowledged_at: new Date().toISOString() }),
    resolve: (id) => setAlert(id, { state: "resolved", resolved_at: new Date().toISOString() }),
    devices: async () => babies.map((b) => b.device),
    addDevice: async (device_id, baby_id, label) => ({ id: device_id, baby_id, label, fw_version: null, online: false, last_seen_at: null, last_seq: null, interval_s: 5 }),
    unlinkDevice: async () => undefined,
    setInterval: async () => ({ sent: true }),
    registerPushToken: async () => undefined,
    systemInfo: async () => info,
    subscribe(babyId, _token, onEvent, onConn) {
      if (!listeners.has(babyId)) listeners.set(babyId, new Set());
      listeners.get(babyId)!.add(onEvent);
      onConn(true);
      return () => listeners.get(babyId)?.delete(onEvent);
    },
  };
}
