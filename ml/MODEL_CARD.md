# Model card: per-baby anomaly model (Layer 3)

**Not clinically validated. Not a diagnostic tool.** It can only raise a "normal" reading to "warning" or add a "concerning trend" note. It can never lower a rule-based severity and never produces "critical".

## Why this model type
The provided dataset (`data/raw/newborn_health_monitoring_with_risk_updated-v4.csv`, 6,000 rows) has only `temperature_c` and `heart_rate_bpm`. It has **no labels, no baby IDs, no timestamps and no age**, and the rows are independent random draws (lag-1 autocorrelation 0.009). So a supervised classifier and per-baby trend learning on it are impossible. We use unsupervised anomaly detection instead.

## Model
- `StandardScaler` + `IsolationForest` (300 trees), trained on **synthetic normal** sequences only. A per-baby rolling z-score check sits beside it (|z| > 3.5 against the baby's own median/MAD baseline).
- Persistence: a reading is flagged only if at least 3 of the last 5 readings are anomalous, so single spikes are ignored.
- Threshold: 99.5th percentile of training-normal anomaly scores.
- Features (`backend/analysis/ml/features.py`, shared by training and runtime): current temp/HR/signal quality; mean, std and slope over 6/24/72-reading windows; deviation and z-score from the baby's own baseline; age in days; gestational age.

## Data
- Training/test: 150 synthetic babies (30% preterm, age 0–90 days, randomised baselines), 30 minutes at 5 s each, scenarios from `analysis/synthetic.py`. **Split by baby** (70/30).
- Real CSV: descriptive pass only (`reports/real_dataset_report.json`).

## Metrics (synthetic held-out babies, per reading). Full numbers in `reports/synthetic_metrics.json`.
| | Precision | Sensitivity | Specificity | F1 |
|---|---|---|---|---|
| Isolation Forest + z (voted) | 0.89 | 0.67 | 0.99 | 0.76 |
| Baseline: rolling z only (voted) | 0.93 | 0.66 | 0.99 | 0.78 |

Per-scenario sensitivity: fever 0.76, hypothermia 0.82, tachycardia 0.62, bradycardia 0.53, slow drift 0.84. The false-flag rate on normal/noisy/dropout/spike sessions is 0.95% of readings.

Labels count a reading as abnormal once the simulated change is at least half-way. So part of the "missed" readings are early in the ramp, and sensitivity per *episode* is higher than per reading. The Isolation Forest does **not** beat the simple z-score baseline on this synthetic data. That is expected, because the synthetic abnormalities are simple shifts. The rule engine catches the same scenarios with sustained thresholds. The model's main job is the slow-drift case that stays inside thresholds.

## Real dataset findings
Read against the term 0–7 day thresholds as skin temperature, 99.7% of rows are above the high-temperature warning and 86% are above the critical value, and 33% have HR < 100. Either the file describes unwell babies, or the temperatures are core (not skin) values, or the data is synthetic with unrealistic ranges. It **must not** be used as the "normal" training baseline.

## Limitations
- Trained and tested only on synthetic data that we generated ourselves, so the metrics are optimistic and circular.
- Finger/clip pulse sensors are not designed for newborns. Motion and poor contact cause errors.
- Skin temperature depends on clothing, room temperature and sensor contact.
- Needs real, labelled, time-stamped neonatal recordings (with ethics approval) before any claim about performance.

## Retrain
`python ml/train.py` (from the repo root). It writes `ml/models/anomaly_model.joblib` and `ml/reports/*.json`. If the model file is missing or fails to load, the backend runs rules-only and logs a warning.
