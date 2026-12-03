"""Train and evaluate the anomaly model.

Why unsupervised: the provided CSV has no labels, no baby IDs and no time order (see docs/INVENTORY.md),
so it cannot train a supervised or per-baby trend model. We train an Isolation Forest on synthetic
*normal* sequences built from published reference ranges, evaluate on synthetic abnormal scenarios
(split by synthetic baby), and run the real CSV through the pipeline as a separate, descriptive report.

Run from the repo root:  python ml/train.py
"""
from __future__ import annotations

import json
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from analysis.engine import AnalysisEngine  # noqa: E402
from analysis.ml.features import FEATURE_NAMES, extract  # noqa: E402
from analysis.ml.model import AnomalyModel  # noqa: E402
from analysis.synthetic import SCENARIOS, SimDevice  # noqa: E402
from analysis.types import BabyContext, Sample  # noqa: E402

REPORTS = ROOT / "ml" / "reports"
MODELS = ROOT / "ml" / "models"
CSV = ROOT / "data" / "raw" / "newborn_health_monitoring_with_risk_updated-v4.csv"
SEED = 42
N_READINGS = 360            # 30 minutes at 5 s
ABNORMAL = [s for s in SCENARIOS if s not in ("normal", "noisy", "dropout", "spike")]


def make_baby(i: int, rng: random.Random) -> tuple[BabyContext, float, float]:
    preterm = rng.random() < 0.3
    ga = rng.uniform(30, 36.9) if preterm else rng.uniform(37, 41.5)
    age = rng.randint(0, 90)
    base_t = rng.uniform(36.1, 36.8)
    base_hr = rng.uniform(150, 165) if preterm else rng.uniform(122, 150)
    return BabyContext(i, age, ga), base_t, base_hr


def simulate(baby: BabyContext, scenario: str, base_t: float, base_hr: float, seed: int, onset: float):
    """Returns list of (feature_row, label, scenario) for one synthetic baby/session."""
    eng = AnalysisEngine.__new__(AnalysisEngine)  # only need the quality gate
    from analysis.rules.config import load_config
    eng.cfg = load_config(); eng.model = None
    dev = SimDevice(f"b{baby.baby_id}", scenario, seed=seed, onset_s=onset, base_temp=base_t, base_hr=base_hr)
    start = datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=seed % 300)
    hist: list[Sample] = []
    rows = []
    for _ in range(N_READINGS):
        p = dev.next_payload(start)
        label = int(dev.is_abnormal_now())
        ts = datetime.fromisoformat(p["ts"].replace("Z", "+00:00"))
        s = Sample(ts, p["temperature_c"], p["heart_rate_bpm"], p["hr_signal_quality"], p["temp_sensor_ok"], p["hr_sensor_ok"])
        tagged, _ = eng.tag(s, hist[-30:], ts)
        hist.append(tagged)
        if len(hist) >= 12:
            rows.append((extract(hist[-240:], baby), label, scenario, len(hist) - 1))
    return rows, hist


def build(n_babies: int, seed: int):
    rng = random.Random(seed)
    data = []
    for i in range(n_babies):
        baby, bt, bh = make_baby(i, rng)
        sc = "normal" if i % 3 == 0 else rng.choice(SCENARIOS)
        rows, _ = simulate(baby, sc, bt, bh, seed * 1000 + i, onset=rng.uniform(600, 1200))
        for x, y, s, idx in rows:
            data.append((i, x, y, s, idx))
    return data


def vote(flags: np.ndarray, groups: np.ndarray) -> np.ndarray:
    """Same 3-of-last-5 persistence rule the runtime uses."""
    out = np.zeros_like(flags)
    for g in np.unique(groups):
        idx = np.where(groups == g)[0]
        f = flags[idx]
        for k in range(len(f)):
            out[idx[k]] = int(f[max(0, k - 4): k + 1].sum() >= 3)
    return out


def metrics(y: np.ndarray, p: np.ndarray) -> dict:
    tn, fp, fn, tp = confusion_matrix(y, p, labels=[0, 1]).ravel()
    return {"precision": round(float(precision_score(y, p, zero_division=0)), 3),
            "recall_sensitivity": round(float(recall_score(y, p, zero_division=0)), 3),
            "specificity": round(float(tn / (tn + fp)) if tn + fp else 0.0, 3),
            "f1": round(float(f1_score(y, p, zero_division=0)), 3),
            "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}, "n": int(len(y))}


def main() -> None:
    REPORTS.mkdir(parents=True, exist_ok=True); MODELS.mkdir(parents=True, exist_ok=True)
    print("generating synthetic babies ...")
    data = build(150, SEED)
    babies = np.array([d[0] for d in data]); X = np.vstack([d[1] for d in data])
    y = np.array([d[2] for d in data]); sc = np.array([d[3] for d in data])
    uniq = np.unique(babies); rng = np.random.default_rng(SEED); rng.shuffle(uniq)
    test_b = set(uniq[: int(len(uniq) * 0.3)])              # split BY BABY, not by row
    te = np.array([b in test_b for b in babies]); tr = ~te
    train_normal = tr & (y == 0)

    pipe = make_pipeline(StandardScaler(), IsolationForest(n_estimators=300, contamination="auto", random_state=SEED))
    pipe.fit(X[train_normal])
    raw_train = -pipe.score_samples(X[train_normal])
    threshold = float(np.quantile(raw_train, 0.995))         # ~0.5% false-flag rate per reading on training normals
    bundle = {"pipeline": pipe, "threshold": threshold, "z_threshold": 3.5, "features": FEATURE_NAMES,
              "version": datetime.now(timezone.utc).strftime("if-%Y%m%d"), "trained_on": "synthetic normal only"}
    model = AnomalyModel(bundle)

    point_if = model.point_flags(X[te]).astype(int)
    voted = vote(point_if, babies[te])
    zi = [FEATURE_NAMES.index("temp_z"), FEATURE_NAMES.index("hr_z")]
    z_only = vote((np.abs(X[te][:, zi]) > 3.0).any(axis=1).astype(int), babies[te])   # baseline: rolling z-score only

    report = {
        "data": "SYNTHETIC test babies (30% held out by baby). NOT real patients.",
        "isolation_forest_plus_z_voted": metrics(y[te], voted),
        "baseline_rolling_z_only_voted": metrics(y[te], z_only),
        "per_scenario_sensitivity": {},
        "false_flag_rate_on_normal_sessions": None,
        "threshold": threshold,
    }
    for s in SCENARIOS:
        m = te & (sc == s)
        if m.sum() == 0:
            continue
        yy, pp = y[m], vote(model.point_flags(X[m]).astype(int), babies[m])
        report["per_scenario_sensitivity"][s] = (round(float(pp[yy == 1].mean()), 3) if (yy == 1).any()
                                                 else f"no abnormal readings; flagged {pp.mean():.1%} of readings")
    nm = te & np.isin(sc, ["normal", "noisy", "dropout", "spike"])
    report["false_flag_rate_on_normal_sessions"] = round(float(vote(model.point_flags(X[nm]).astype(int), babies[nm]).mean()), 4)

    joblib.dump(bundle, MODELS / "anomaly_model.joblib")
    (REPORTS / "synthetic_metrics.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    real_dataset_report()


def real_dataset_report() -> None:
    """The real CSV: no labels/time/ID, so only a descriptive pass. Rows are fed as independent readings."""
    from analysis.rules.config import load_config
    cfg = load_config()
    df = pd.read_csv(CSV)
    g, _ = cfg.select_group(5, 39.0)
    th = {k: v["value"] for k, v in g["thresholds"].items()}
    out = {
        "file": CSV.name, "rows": int(len(df)), "missing": int(df.isna().sum().sum()),
        "labels_present": False, "time_order_present": False, "baby_id_present": False,
        "note": "Cannot compute precision/recall/sensitivity: the file has no labels. Values are compared "
                "with the term 0-7 day thresholds as if they were skin temperature (measurement site unknown).",
        "share_temp_above_warning": round(float((df.temperature_c > th["TEMP_HIGH_WARN"]).mean()), 3),
        "share_temp_above_critical": round(float((df.temperature_c > th["TEMP_HIGH_CRIT"]).mean()), 3),
        "share_hr_below_warning": round(float((df.heart_rate_bpm < th["HR_LOW_WARN"]).mean()), 3),
        "share_hr_below_critical": round(float((df.heart_rate_bpm < th["HR_LOW_CRIT"]).mean()), 3),
        "describe": json.loads(df.describe().round(2).to_json()),
    }
    (REPORTS / "real_dataset_report.json").write_text(json.dumps(out, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "describe"}, indent=2))


if __name__ == "__main__":
    main()
