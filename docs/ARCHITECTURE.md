# Architecture

Changes from the original prompt (your decisions, 2026-12-02):
- **Pico 2 W firmware** in `firmware/pico/` (MicroPython). Heart rate comes from an **AD8232 ECG** module (R-peak detection at 250 Hz, lead-off pins). The simulator in `tools/` publishes the same contract for testing without hardware.
- **Mobile app is Expo (React Native + TypeScript), Android target**, not Flutter.

## Data flow

```
tools/simulator.py (fake devices) --MQTT/TLS:8883--> HiveMQ Cloud --MQTT/TLS--> FastAPI backend
                                                                                   |
        +--------------------------------------------------------------------------+
        | mqtt_client -> validator -> DB -> analysis engine -> alert manager        |
        |                                   (quality gate -> rules -> ML -> explain)|
        +--------------------------------------------------------------------------+
                                         |
                 REST + WebSocket (JWT)  |  FCM push (+ optional Telegram)
                                         v
                              Expo Android app (mobile/)
```

1. **Simulator** publishes `baby-monitor/{device_id}/telemetry` (QoS 1) and a retained `status` with Last Will `offline`.
2. **Backend MQTT client** (paho, its own network thread) passes messages to the asyncio loop with `run_coroutine_threadsafe`, so FastAPI never blocks.
3. **Validator** (Pydantic). Malformed messages are logged to `ingest_errors`, never crash. `seq` detects duplicates (dropped) and gaps (recorded on the reading).
4. **Analysis engine**, in strict order of authority:
   - **Quality gate** gives `valid` / `questionable` / `invalid`. Invalid produces "check the sensor", never a health alert.
   - **Rules** (`backend/analysis/rules/thresholds.yaml`) set severity and are the *only* source of `critical`.
   - **ML** (per-baby residual z-score + Isolation Forest) can raise normal to warning, never lower. If the model is missing it falls back to rules only, logged.
   - **Explanation**: the template is sent immediately. The optional LLM (EN + AR) is attached afterwards, only if it passes a post-check.
5. **Alert manager**: open / acknowledged / resolved, dedup + cooldown, escalation of unacknowledged critical alerts, FCM (high-priority channel for critical), optional Telegram.
6. **Expo app**: REST for history, WebSocket per baby for live data. Gets its FCM token through `expo-notifications` (needs a development build, not Expo Go).

## Database

SQLAlchemy 2 models in `backend/app/db/models.py`. SQLite by default (`DATABASE_URL`), PostgreSQL via `docker-compose.yml`. Reference SQL is in `backend/migrations/0001_initial.sql`.

| Table | Reason |
|---|---|
| `users` | Parent/caregiver logins (JWT) |
| `babies` | Birth date + gestational age, needed to pick age-specific thresholds |
| `baby_caregivers` | Several caregivers per baby |
| `devices` | Device to baby mapping, last seen, online state, firmware version |
| `readings` | Validated telemetry. Unique `(device_id, seq)` blocks duplicates. |
| `device_status_events` | Online/offline history |
| `ingest_errors` | Rejected messages, kept for debugging |
| `analyses` | Quality, rule hits, ML score, final severity, texts |
| `alerts` | Lifecycle, dedup key, escalation count |
| `push_tokens` | FCM tokens |
| `audit_log` | Append-only record of every analysis and alert action |

## Safety rules carried everywhere

- Thresholds live only in `thresholds.yaml`, each with `source` and `clinically_reviewed: false`. The API exposes the flag and the app shows "thresholds not clinically reviewed".
- Skin temperature (MAX30205-type sensor) caveat shown in rules and explanations.
- No diagnoses, medications or doses from any model or LLM. Critical messages tell the parent to contact emergency services or their doctor now.
- No claims of clinical accuracy anywhere.
