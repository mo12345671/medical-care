# Progress

Last update: 2026-12-03. Project folder: `Desktop\neonatal-monitor`.

## Done

| Phase | What | Tested |
|---|---|---|
| 0 Inventory & plan | `docs/INVENTORY.md`, `docs/ARCHITECTURE.md`, `.env` (HiveMQ), `.gitignore`, `.env.example` | n/a |
| 1 Pico 2 W firmware | MicroPython. MAX30205 skin temp + **AD8232 ECG** (R-peak detection at 250 Hz, 50 Hz mains filter, lead-off pins). Wi-Fi, MQTT/TLS, Last Will, NTP, watchdog, backoff, offline buffer, commands | ✅ desktop tests: BPM within 3 of the truth from 60–250 bpm; noise, flat signal and electrodes off → `null` |
| 2 HiveMQ link | Simulator (9 scenarios), subscriber, sample messages, `docs/mqtt_schema.json` | ✅ **live test on your cluster: 58/58 messages received and analysed** |
| 3 FastAPI backend | MQTT bridge, validation, DB (11 tables), REST + JWT, WebSocket, offline detection, audit log, demo data | ✅ |
| 4 Analysis engine | Quality gate → rules (`thresholds.yaml`, 5 age groups, unreviewed) → ML (raise-only) → EN/AR templates + optional LLM with safety post-check | ✅ table-driven tests |
| 4 ML | Isolation Forest + per-baby z-score, model card, reports | ✅ synthetic: sensitivity 0.68, specificity 0.99 |
| 5 Alerts | States, dedup/cooldown, escalation, auto-resolve, **Firebase FCM**, Telegram option, emergency line on critical | ✅ |
| 6 Expo app | Login, Disclaimer, Home, Live, Insights, Alerts, Profile, Devices, Settings; EN/AR + RTL; mock backend | ✅ typecheck clean, **10/10 screen tests**, Android bundle builds (1,640 modules) |
| 7 Docs/deploy | `README.md`, `docker-compose.yml`, `backend/Dockerfile`, `tools/e2e.py` | partly |

**Python tests: 128 passed, 0 failed.**

## App link (demo mode)
`exp://192.168.1.2:8081`. Open it in **Expo Go** on a phone that is on the **same Wi-Fi** as the laptop. The laptop must be on and running the dev server.
A public link that works anywhere wasn't possible: Expo's tunnel servers were unreachable on 2026-12-03 because the internet connection kept dropping.

## Only you can do
- **Firebase:** create the project, then put `google-services.json` in `mobile/` and the service-account JSON in `secrets/`. Steps are in README §2.
- **Pico:** flash MicroPython, install `umqtt.simple`, upload the files. Steps are in README §3. **Run on battery only while electrodes are on a baby.**
- **Clinician review** of `backend/analysis/rules/thresholds.yaml`.
- **Installable APK:** needs your free Expo account: `npx eas-cli@latest login`, then `eas build -p android --profile preview`.
