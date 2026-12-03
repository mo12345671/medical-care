# Neonatal Monitor

Home monitoring of a newborn's **skin temperature** and **heart rate** with a Raspberry Pi Pico 2 W, HiveMQ Cloud, a FastAPI backend with a hybrid analysis engine, and an Expo (React Native) Android app.

> **Not a medical device.** This project supports monitoring at home. It does not replace medical care or a certified medical device and has **not** been clinically validated. All alert thresholds are **unreviewed engineering estimates** (`clinically_reviewed: false`). A qualified neonatal clinician must review them before any real use. If you are worried about a baby, contact a doctor or emergency services. Do not wait for an app.

## Architecture

```
Pico 2W (MicroPython)                         FastAPI backend (backend/)
 MAX30205 skin temp (I2C)                      MQTT bridge (paho thread) ──► validator (Pydantic)
 AD8232 ECG (ADC + lead-off pins) ──MQTT/TLS──►  │                            │
 Wi-Fi, NTP, watchdog, offline buffer  HiveMQ    ▼                            ▼
                                       Cloud   DB (SQLite / PostgreSQL) ◄── analysis engine
                                                 │                            1 data-quality gate
 tools/simulator.py (fake devices) ──MQTT/TLS──►  │                            2 rules (thresholds.yaml) = authority
                                                 │                            3 ML anomaly model (raise-only)
                                                 ▼                            4 explanation: template → optional LLM
                                               alert manager (dedup, cooldown, escalation)
                                                 │                 │
                                     REST + WebSocket (JWT)    FCM push (+ optional Telegram)
                                                 ▼                 ▼
                                           Expo Android app (mobile/)
```

| Folder | What |
|---|---|
| `firmware/pico/` | MicroPython firmware: `main.py`, `sensors/max30205.py`, `sensors/ecg.py` (AD8232), `net/`, `config.example.py` |
| `backend/` | FastAPI app (`app/`), analysis engine (`analysis/`), notifications (`notifications/`), tests |
| `backend/analysis/rules/thresholds.yaml` | **The only place thresholds live.** Sources and review flags are included. |
| `ml/` | Training/evaluation (`train.py`), model, `MODEL_CARD.md`, `reports/` |
| `mobile/` | Expo SDK 58 Android app (Expo Router, React Query, Zustand, i18next EN/AR + RTL) |
| `tools/` | MQTT simulator, subscriber, sample messages, e2e test, schema generator |
| `docs/` | `INVENTORY.md`, `ARCHITECTURE.md`, `mqtt_schema.json` |

## 1. HiveMQ Cloud
1. Create a free cluster at console.hivemq.cloud. Under **Access Management**, create credentials with publish/subscribe permission.
2. Copy `.env.example` to `.env` and fill in `HIVEMQ_HOST` (the cluster URL, without a port), `HIVEMQ_PORT=8883`, `HIVEMQ_USERNAME` and `HIVEMQ_PASSWORD`.
3. Test the link:
   ```powershell
   backend\.venv\Scripts\python tools\subscriber.py
   ```
   ```powershell
   backend\.venv\Scripts\python tools\simulator.py --all --interval 2
   ```

## 2. Firebase (push notifications)
1. Create a project at console.firebase.google.com and add an **Android app** with package `com.example.neonatalmonitor` (change it in `mobile/app.config.ts` if you like).
2. Download `google-services.json` into `mobile/`. It is gitignored.
3. In **Project settings → Service accounts**, generate a private key. Save it as `secrets/firebase-service-account.json` (gitignored) and set `FIREBASE_CREDENTIALS_PATH` in `.env` to its full path.
4. Without these files the backend still runs, but it logs notifications instead of sending them.

## 3. Pico 2 W firmware (Thonny)

**Wiring**

| Module | Pin | Pico 2 W |
|---|---|---|
| MAX30205 | VCC / GND | 3V3 OUT / GND |
| MAX30205 | SDA / SCL | GP0 / GP1 (I2C0) |
| AD8232 | 3.3V / GND | 3V3 OUT / GND |
| AD8232 | OUTPUT | GP26 (ADC0) |
| AD8232 | LO+ / LO- | GP14 / GP15 (lead-off detection) |
| AD8232 | SDN | GP16 (optional; held high = running) |

> **Electrical safety:** while the ECG electrodes are on a baby, power the Pico **from a battery only**. Never connect it by USB to a mains-powered PC or charger. The AD8232 board has no medical isolation. Use small neonatal ECG electrodes, and stop if the skin gets irritated.

**Flashing**
1. Hold BOOTSEL, plug in the Pico 2 W, and copy the MicroPython **Pico 2 W** `.uf2` onto the `RP2350` drive.
2. In Thonny, select *MicroPython (Raspberry Pi Pico)*. In the shell, run: `import network, mip; w=network.WLAN(network.STA_IF); w.active(True); w.connect("SSID","PASS")`, then `mip.install("umqtt.simple")`.
3. Copy `firmware/pico/config.example.py` to `config.py` and fill in Wi-Fi, HiveMQ and `DEVICE_ID`.
4. Upload `main.py`, `config.py`, `telemetry.py`, `sensors/` and `net/` to the Pico (*File → Save as → Raspberry Pi Pico*), then reset.

The device publishes every 5 s. It reports `heart_rate_bpm: null` with low quality when the ECG signal is bad, and `hr_sensor_ok: false` when an electrode is off. It never reports a guessed value.

## 4. Backend
```powershell
cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt anthropic
```
```powershell
cd backend; .venv\Scripts\uvicorn app.main:app --host 0.0.0.0 --port 8000
```
- API docs: http://localhost:8000/docs. A demo account is created on first start: `demo@example.com`, password = `DEMO_PASSWORD` in `.env` (set a strong one), with 9 babies linked to `device01`–`device09`. These match `tools/simulator.py --all`.
- Docker (PostgreSQL): `docker compose up --build`.

### Environment variables (`.env`)
| Variable | Meaning |
|---|---|
| `HIVEMQ_HOST`, `HIVEMQ_PORT`, `HIVEMQ_USERNAME`, `HIVEMQ_PASSWORD`, `MQTT_TLS` | Broker connection |
| `DATABASE_URL` | Default SQLite file; Docker uses PostgreSQL |
| `JWT_SECRET`, `JWT_EXPIRE_MINUTES` | App login tokens |
| `OFFLINE_AFTER_SECONDS` | No data for this long → "monitor disconnected" alert |
| `ESCALATION_AFTER_SECONDS` | Unacknowledged critical alert → reminder push (max 5) |
| `ALERT_COOLDOWN_SECONDS` | Same condition is not pushed again within this time |
| `ML_MODEL_PATH` | Empty = `ml/models/anomaly_model.joblib`; if missing → rules only |
| `FIREBASE_CREDENTIALS_PATH` | Service-account JSON for FCM |
| `TELEGRAM_ENABLED`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Optional Telegram channel |
| `LLM_PROVIDER` (`none`/`anthropic`), `ANTHROPIC_API_KEY`, `LLM_MODEL` | Optional AI-written explanations (backend only) |

### Real data on the phone from any network (laptop server)
**One-time setup for a fixed address (recommended):**
1. Create a free account at https://dashboard.ngrok.com. Copy **Your Authtoken**, and under **Domains** create your free static domain (e.g. `name.ngrok-free.app`).
2. Put them in `.env` as `NGROK_AUTHTOKEN=` and `NGROK_DOMAIN=`, and save `ngrok.exe` (from https://ngrok.com/download, Windows) as `tools/bin/ngrok.exe`.
3. In GitHub: repo **Settings → Secrets and variables → Actions → New repository secret**, name `SERVER_URL`, value `https://name.ngrok-free.app`. Re-run the **Android APK** workflow; the new APK has the address built in.

**Every time:** double-click **`start-server.bat`**, wait for **READY**, open the app. The window also shows the sign-in password (`DEMO_PASSWORD` in `.env`).

Without ngrok settings the script falls back to a free Cloudflare tunnel (`tools/bin/cloudflared.exe`) whose address changes each time; paste it on the sign-in screen (**Real monitor → Server address**).

On the Pico, set `DEVICE_ID = "device01"` in `config.py` (shown as "Baby Normal"), or add your own device ID under **More → Devices**. Keep the laptop on with the lid open; the script stops Windows from sleeping.

## 5. Android app (Expo)
**Ready-made APK:** https://github.com/mo12345671/medical-care/releases/download/latest-apk/neonatal-monitor.apk (built by GitHub on every push to `main`). Choose **Demo** or **Real monitor** on the sign-in screen.

```powershell
cd mobile; npm install
```
- **Mock mode (no server):** `$env:EXPO_PUBLIC_MOCK="1"; npx expo start`, then open it in Expo Go. Any email and password work. Push notifications don't work in Expo Go.
- **Real backend:** set `EXPO_PUBLIC_API_URL` (your PC's LAN IP, e.g. `http://192.168.1.20:8000`) and build a development build with `npx expo run:android`, or `npx eas-cli@latest build -p android --profile preview` for an installable APK. FCM push needs a development build and `google-services.json`.
- Screens: Login, Disclaimer (first launch + Settings), Home, Live (charts), AI Insights, Alerts (acknowledge/resolve), Baby profile, Devices, Settings (language EN/AR, system status, "thresholds not clinically reviewed").

## Tests
```powershell
cd backend; .venv\Scripts\python -m pytest -q tests ..\firmware\tests
```
```powershell
cd mobile; npm test; npx tsc --noEmit
```
```powershell
backend\.venv\Scripts\python tools\e2e.py --api http://localhost:8000
```
The e2e test sends every scenario through HiveMQ to the running backend and checks the final severity.

## MQTT contract
Topics: `baby-monitor/{device_id}/telemetry` (QoS 1), `…/status` (retained, Last Will `offline`), `…/alerts`, `…/commands`. JSON Schema: `docs/mqtt_schema.json` (regenerate with `tools/gen_schema.py`). Sample messages (normal, borderline, abnormal, sensor fault, missing fields, malformed JSON, impossible values, weak signal) are in `tools/sample_messages/`.

```json
{"device_id": "device01", "seq": 1532, "ts": "2026-12-02T18:30:05Z", "temperature_c": 36.9, "heart_rate_bpm": 142,
 "hr_signal_quality": 0.82, "temp_sensor_ok": true, "hr_sensor_ok": true, "fw_version": "0.1.0"}
```

## How severity is decided
1. **Data quality gate.** Sensor flags, physically impossible values, impossible jumps, weak ECG signal, stale or future timestamps and data gaps make a reading `valid`, `questionable` or `invalid`. An invalid reading gives "check the sensor" and **never** a health alert.
2. **Rules** (`thresholds.yaml`, by age in days and preterm/term) are the **only** source of `critical`. A condition must persist (for example 3 readings over 20–30 s), so a single spike never alerts. A critical result on a weak signal is capped at warning.
3. **ML** (Isolation Forest + per-baby z-score, with a 3-of-5 vote) can only raise normal to warning or add a "concerning trend" note. If the model is missing or fails, the engine runs rules only.
4. **Explanation**: fixed EN/AR templates for every rule are sent immediately. The optional LLM sees only the structured result, and a post-check rejects medications, doses, diagnoses and severity words that don't match. Every critical message tells the parent to contact emergency services or their doctor now.

## Known limitations
- **Skin temperature, not core.** The MAX30205 reads skin temperature, which runs about 0.5–1 °C below core and changes with clothing, room temperature and sensor contact.
- **AD8232 ECG** is a hobby module, not a medical ECG. It has no isolation and is sensitive to movement and electrode contact. A single lead gives heart rate only, not a diagnostic ECG.
- **Thresholds are not clinically reviewed.** The app shows this while any flag is false.
- **ML validation is limited.** The provided dataset has no labels, baby IDs or timestamps. The model is trained and evaluated on synthetic data (sensitivity 0.68, specificity 0.99 per reading). It is no better than a simple z-score baseline. See `ml/MODEL_CARD.md`.
- Push notifications can be delayed or blocked by Android battery settings or network problems. Never rely on the app alone.
