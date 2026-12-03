export type Severity = "normal" | "warning" | "critical";
export type Quality = "valid" | "questionable" | "invalid";

export interface Baby {
  id: number; name: string; birth_date: string; gestational_age_weeks: number;
  sex: string | null; birth_weight_g: number | null; notes: string;
  age_days: number; preterm: boolean; rule_group: string;
}
export interface Reading {
  id: number; device_id: string; baby_id: number | null; seq: number; ts: string;
  temperature_c: number | null; heart_rate_bpm: number | null; hr_signal_quality: number;
  temp_sensor_ok: boolean; hr_sensor_ok: boolean; quality: Quality; temp_status: Quality; hr_status: Quality;
  gap_before: number;
}
export interface Analysis {
  id: number; reading_id: number; baby_id: number; ts: string; quality: Quality; quality_issues: string[];
  severity: Severity; rule_ids: string[]; rule_group: string; ml_available: boolean; ml_score: number | null;
  ml_flagged: boolean; ml_raised: boolean; trend: Record<string, number | null>;
  recommendations: { en: string; ar: string }[]; explanation_en: string; explanation_ar: string;
  explanation_source: "template" | "llm";
}
export type AlertState = "open" | "acknowledged" | "resolved";
export interface Alert {
  id: number; baby_id: number | null; device_id: string | null; category: "health" | "sensor" | "device_offline";
  severity: Severity; state: AlertState; title: string; rule_ids: string[];
  temperature_c: number | null; heart_rate_bpm: number | null; message_en: string; message_ar: string;
  recommendation_en: string; recommendation_ar: string; created_at: string; last_seen_at: string;
  acknowledged_at: string | null; resolved_at: string | null; escalation_count: number;
}
export interface Device {
  id: string; baby_id: number | null; label: string; fw_version: string | null; online: boolean;
  last_seen_at: string | null; last_seq: number | null; interval_s: number;
}
export interface Latest { reading: Reading | null; analysis: Analysis | null; devices: Device[] }
export interface SystemInfo {
  thresholds_clinically_reviewed: boolean; thresholds_warning: string | null; skin_temperature_note: string;
  ml_available: boolean; llm_enabled: boolean; push_enabled: boolean; mqtt_connected: boolean;
  disclaimer: { en: string; ar: string };
}
export interface BabyInput { name: string; birth_date: string; gestational_age_weeks: number; sex?: string | null; birth_weight_g?: number | null; notes?: string }

export type LiveEvent =
  | { event: "reading"; baby_id: number; data: Reading }
  | { event: "analysis" | "analysis_explained"; baby_id: number; data: Analysis }
  | { event: "alert"; baby_id: number; data: Alert }
  | { event: "status"; baby_id: number; data: { device_id: string; online: boolean } }
  | { event: "hello" | "pong"; baby_id: number; data: Record<string, never> };

export interface Api {
  login(email: string, password: string): Promise<string>;
  register(email: string, password: string, language: string): Promise<string>;
  babies(): Promise<Baby[]>;
  createBaby(b: BabyInput): Promise<Baby>;
  updateBaby(id: number, b: Partial<BabyInput>): Promise<Baby>;
  latest(babyId: number): Promise<Latest>;
  readings(babyId: number, startIso: string, endIso?: string): Promise<Reading[]>;
  analyses(babyId: number, startIso: string): Promise<Analysis[]>;
  alerts(babyId: number, state?: string): Promise<Alert[]>;
  acknowledge(alertId: number): Promise<Alert>;
  resolve(alertId: number): Promise<Alert>;
  devices(): Promise<Device[]>;
  addDevice(deviceId: string, babyId: number, label: string): Promise<Device>;
  unlinkDevice(deviceId: string): Promise<void>;
  setInterval(deviceId: string, seconds: number): Promise<{ sent: boolean }>;
  registerPushToken(token: string): Promise<void>;
  systemInfo(): Promise<SystemInfo>;
  /** Live events for one baby. Returns an unsubscribe function. */
  subscribe(babyId: number, token: string, onEvent: (e: LiveEvent) => void, onConn: (up: boolean) => void): () => void;
}
