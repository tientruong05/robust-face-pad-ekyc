"""scripts/bootstrap_seedavg.py — paired bootstrap CI cho delta TRUNG BÌNH 5 SEED.

Tệp này dùng để (theo yêu cầu của thầy: bootstrap phải nhất quán với báo cáo 5-seed):
- Với mỗi điều kiện, resample test set B=5000 lần.
- Mỗi lần: tính metric cho từng seed (baseline + robust), lấy delta = baseline - robust,
  rồi lấy TRUNG BÌNH qua 5 seed -> phân phối bootstrap của delta trung bình 5 seed.
- CI 95% = percentile 2.5 / 97.5.

Lưu ý: metric dùng prediction tại frozen threshold (F1/ACER) và probability (AUC).

Chạy:
    python -m scripts.bootstrap_seedavg
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SEEDS = [123, 456, 789, 101, 202]
RAW = Path("results/raw")
OUT = Path("results/multiseed/bootstrap_seedavg.csv")
B = 5000

CONDITIONS = [
    ("clean", "-"),
    ("noise", "high"),
    ("jpeg", "30"),
    ("blur", "strong"),
    ("resize", "25"),
    ("brightness", "bright"),
]
DEG_PREFIX = {
    "baseline": {"jpeg": "E02", "resize": "E03", "blur": "E04", "noise": "E05", "brightness": "E06"},
    "robust": {"jpeg": "E08", "resize": "E09", "blur": "E10", "noise": "E11", "brightness": "E12"},
}


def _pred_path(tag, cond, sev, seed):
    if cond == "clean":
        model = "E01_baseline" if tag == "baseline" else "E07_robust"
        return RAW / f"{model}_seed{seed}_clean_predictions.csv"
    return RAW / f"{DEG_PREFIX[tag][cond]}_{cond}{sev}_seed{seed}_predictions.csv"


def _fast_auc(y, p):
    order = np.argsort(p, kind="stable")
    ranks = np.empty(len(p), dtype=np.float64)
    ranks[order] = np.arange(1, len(p) + 1)
    n_pos = int(y.sum())
    n_neg = len(y) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    return (ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def _f1_acer(y, pred):
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
    ap = fn / (fn + tp) if (fn + tp) else 0.0
    bp = fp / (fp + tn) if (fp + tn) else 0.0
    return f1, (ap + bp) / 2


def main() -> None:
    rng = np.random.default_rng(0)
    rows = []
    for cond, sev in CONDITIONS:
        data = {}
        for tag in ("baseline", "robust"):
            ys, preds, probs = [], [], []
            for s in SEEDS:
                df = pd.read_csv(_pred_path(tag, cond, sev, s))
                ys.append(df["label"].values.astype(int))
                preds.append(df["prediction"].values.astype(int))
                probs.append(df["probability_spoof"].values.astype(float))
            data[tag] = (ys, preds, probs)
        n = len(data["baseline"][0][0])

        d_f1 = np.empty(B)
        d_acer = np.empty(B)
        d_auc = np.empty(B)
        for b in range(B):
            idx = rng.integers(0, n, n)
            f1s, acers, aucs = [], [], []
            for k in range(len(SEEDS)):
                yb = data["baseline"][0][k][idx]
                f1_b, ac_b = _f1_acer(yb, data["baseline"][1][k][idx])
                f1_r, ac_r = _f1_acer(yb, data["robust"][1][k][idx])
                auc_b = _fast_auc(yb, data["baseline"][2][k][idx])
                auc_r = _fast_auc(yb, data["robust"][2][k][idx])
                f1s.append(f1_b - f1_r)
                acers.append(ac_b - ac_r)
                aucs.append(auc_b - auc_r)
            d_f1[b] = np.mean(f1s)
            d_acer[b] = np.mean(acers)
            d_auc[b] = np.mean(aucs)

        for metric, arr in (("f1", d_f1), ("acer", d_acer), ("auc", d_auc)):
            lo, hi = np.percentile(arr, [2.5, 97.5])
            rows.append({"condition": cond, "severity": sev, "metric": metric,
                         "delta_mean": round(float(arr.mean()), 5),
                         "ci_low": round(float(lo), 5), "ci_high": round(float(hi), 5)})
        print(f"  {cond} {sev}: dF1={d_f1.mean():+.3f} [{np.percentile(d_f1,2.5):+.3f},"
              f"{np.percentile(d_f1,97.5):+.3f}]")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print("da luu:", OUT)


if __name__ == "__main__":
    main()
