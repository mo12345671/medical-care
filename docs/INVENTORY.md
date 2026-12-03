# Inventory (Phase 0)

Date: 2026-12-02

## Files found

| Path | What it is |
|---|---|
| `neonatal_monitor_prompt.md` (your Desktop) | Build instructions. Read in full. |
| `data/raw/newborn_health_monitoring_with_risk_updated-v4.csv` | Dataset, copied from your Downloads folder. |
| `docs/SPEC.md` | **Not found.** The prompt refers to it, but no copy was provided. |
| Database schema / SQL files | **None found.** |
| Existing backend code | **None found.** |
| Existing firmware | **None.** Firmware is out of scope by your decision. |

The project starts from an empty repository. Nothing existing is being replaced.

## Dataset: `newborn_health_monitoring_with_risk_updated-v4.csv`

- Rows: **6,000** (plus 1 header line)
- Columns: **2**
- Missing values: **0**, no malformed rows
- Exact duplicate rows: 5,484 (expected: only ~516 distinct value pairs exist at this precision)

| Column | Type | Unit (assumed) | Min | P5 | Median | Mean | SD | P95 | Max |
|---|---|---|---|---|---|---|---|---|---|
| `temperature_c` | float, 1 decimal | °C | 37.2 | 37.9 | 38.4 | 38.40 | 0.32 | 38.9 | 39.5 |
| `heart_rate_bpm` | integer | beats/min | 80 | 92 | 102 | 101.7 | 5.65 | 111 | 120 |

### What is missing from the dataset

- **No label column.** The filename says "with_risk", but there is no risk / label / class column in the file.
- **No baby or patient ID.** Splitting by baby is impossible.
- **No timestamp or sequence.** The sampling rate is unknown.
- **No age (days) and no gestational age.**
- **No signal-quality or sensor-status fields.**
- **No note on where the temperature was measured** (skin, axillary, rectal).

### Statistical checks

- Temperature and HR are uncorrelated (r = 0.002).
- Lag-1 autocorrelation of temperature is 0.009, so consecutive rows are unrelated. **This is not a time series.** It looks like independent random draws.
- The distribution is the same in every block of 1,000 rows. There is no drift, event, or episode anywhere in the file.
- Both columns look like they were sampled from roughly normal distributions (temp ≈ N(38.4, 0.32), HR ≈ N(102, 5.7)).

### Clinical plausibility (flag, not a diagnosis)

- **92% of rows (5,511 / 6,000) have temperature ≥ 38.0 °C.** Common neonatal references treat a core temperature of 38.0 °C or higher as fever. A skin sensor would normally read *lower* than core, not higher.
- **33% of rows (2,001) have HR < 100 bpm**, and the median is 102. Common references put the normal newborn resting HR at about 100–160 (often 120–160) bpm. No row is above 120.
- So if this file represents "normal" babies, it contradicts the published ranges. If it represents "at-risk" babies, it is missing the label that says so.

### What this dataset can support

| Use | Supported? | Why |
|---|---|---|
| Supervised classifier | **No** | No labels |
| Per-baby trend / anomaly model | **No** | No baby IDs and no time order |
| Split by baby | **No** | No baby IDs |
| Age-specific thresholds | **No** | No age or gestational age |
| Training an anomaly model as the "normal" baseline | **Not safe** | The model would learn fever and low HR as normal and miss them |
| Test set for the pipeline (validator, rules, explanations) | **Yes** | Clean, complete numeric rows |
| Fitting value ranges for the simulator | **Partly** | Only if we know what population it represents |

**Proposed ML approach (pending your answers):** unsupervised, per-baby anomaly detection on live data. Each baby gets a rolling baseline (median and MAD over the first hours, then updated) with a residual/z-score model, plus an Isolation Forest on rolling-window features. It gets trained on simulator data built from published reference ranges, with real and synthetic metrics reported separately. This CSV would be used only for testing, not as the definition of "normal". If you have a version with a risk label, plus baby ID and time, the plan changes to the supervised path (gradient boosting vs logistic regression baseline, split by baby).

## Database

No schema exists. A proposed initial schema is in `backend/migrations/proposed/0001_initial.sql`, with a reason for each table in `docs/ARCHITECTURE.md`. **It has not been applied.** It waits for your approval.

## Credentials received

- HiveMQ username and password: stored only in `.env`, which is gitignored and never committed. The cluster **host URL is missing**.

## Open questions

1. **HiveMQ cluster host** (e.g. `xxxxxxxx.s1.eu.hivemq.cloud`). I have the username and password but not the host.
2. **Where is `docs/SPEC.md`?** Please send it or paste it. Screens, fields and age groups may depend on it.
3. **Dataset labels:** is there a version of the CSV with the "risk" column (the filename suggests one existed)? What do the rows represent: healthy babies, sick babies, or random synthetic data?
4. **Temperature site in the dataset:** skin, axillary or rectal?
5. **Database:** OK to use PostgreSQL (Docker), with SQLite for local dev/tests?
6. **Push notifications:** OK to send through FCM directly with the Firebase Admin SDK? The Expo app gets the native FCM token. This needs an Expo *development build*; Expo Go cannot receive FCM.
7. **LLM provider** for the explanation layer: Anthropic Claude, OpenAI, or none for now (templates only)?
8. **Data source for the app now that firmware is out:** is telemetry from the simulator enough for every phase, or is there another device publishing to HiveMQ that I should match?
