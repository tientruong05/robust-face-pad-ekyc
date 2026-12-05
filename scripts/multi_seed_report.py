"""scripts/multi_seed_report.py — gộp kết quả 5 seed (mean ± SD) + paired bootstrap CI.

Tệp này dùng để:
- Đọc kết quả của 5 training seed (E01 baseline + E07 robust).
- Tổng hợp mean ± SD cho clean metrics, 16 degradation conditions, aggregate, worst-case.
- Paired bootstrap 95% CI (5,000 resamples) cho ΔF1 / ΔACER / ΔAUC giữa E01 và E07
  trên CÙNG fixed test samples.

CHẠY SAU khi đã train xong 10 runs + đánh giá (xem README).

Cách dùng:
    python -m scripts.multi_seed_report --seeds 123 456 789 101 202
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Đảm bảo in được tiếng Việt khi redirect ra file (tránh UnicodeEncodeError cp1252).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RAW = Path("results/raw")
TABLES = Path("results/tables")
OUT = Path("results/multiseed")

CLEAN_METRICS = ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc",
                 "apcer", "bpcer", "acer"]
DEG_METRICS = ["f1", "roc_auc", "apcer", "bpcer", "acer"]


def _mean_sd(values: list[float]) -> tuple[float, float]:
    return float(np.mean(values)), float(np.std(values))


def clean_summary(seeds: list[int]) -> None:
    print("\n=== CLEAN TEST (mean ± SD over seeds, frozen threshold) ===")
    rows = []
    for exp_prefix in ["E01_baseline", "E07_robust"]:
        for metric in CLEAN_METRICS:
            vals = []
            for seed in seeds:
                f = RAW / f"{exp_prefix}_seed{seed}_clean.json"
                if not f.is_file():
                    f = RAW / f"{exp_prefix}_seed{seed}.json"
                if f.is_file():
                    v = json.load(open(f, encoding="utf-8"))[metric]
                    if v is not None:
                        vals.append(v)
            if vals:
                m, sd = _mean_sd(vals)
                rows.append({"exp": exp_prefix, "metric": metric,
                             "mean": round(m, 4), "sd": round(sd, 4)})
    df = pd.DataFrame(rows)
    print(df.to_string(index=False))
    df.to_csv(OUT / "clean_multiseed.csv", index=False)


def degradation_summary(seeds: list[int]) -> None:
    print("\n=== 16 DEGRADATION (mean ± SD over seeds) ===")
    out_rows = []
    for tag in ["baseline", "robust"]:
        for seed in seeds:
            f = TABLES / f"degradation_{tag}_seed{seed}.csv"
            if not f.is_file():
                continue
            df = pd.read_csv(f)
            for _, row in df.iterrows():
                if row["condition"] == "clean":
                    continue
                out_rows.append({
                    "tag": tag, "seed": seed,
                    "condition": row["condition"], "severity": row["severity"],
                    **{m: row[m] for m in DEG_METRICS},
                })
    if not out_rows:
        print("  CHUA CO per-seed degradation tables (chay grid truoc).")
        return
    df = pd.DataFrame(out_rows)
    grp = df.groupby(["tag", "condition", "severity"])
    summary = grp[DEG_METRICS].agg(["mean", "std"]).round(4)
    summary.to_csv(OUT / "degradation_multiseed.csv")
    # aggregate over 16 conditions per seed
    agg_rows = []
    for (tag, seed), g in df.groupby(["tag", "seed"]):
        agg_rows.append({"tag": tag, "seed": seed,
                         **{f"mean_{m}": g[m].mean() for m in DEG_METRICS}})
    agg = pd.DataFrame(agg_rows)
    print("  mean over 16 conditions (per seed):")
    print(agg.groupby("tag")[[f"mean_{m}" for m in DEG_METRICS]].agg(["mean", "std"]).round(4))
    agg.to_csv(OUT / "aggregate_multiseed.csv", index=False)


def _fast_auc(y, p):
    """AUC nhanh theo công thức hạng (khớp sklearn với xác suất liên tục)."""
    order = np.argsort(p, kind="stable")
    ranks = np.empty(len(p), dtype=np.float64)
    ranks[order] = np.arange(1, len(p) + 1)
    n_pos = int(y.sum())
    n_neg = len(y) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    return (ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def paired_bootstrap_ci(y, v1, v2, metric, B=5000, rng_seed=0):
    """Paired bootstrap 95% CI cho delta = model1 - model2.

    metric="auc": v1/v2 là probability_spoof (threshold-free).
    metric="f1"/"acer": v1/v2 là prediction (đã threshold tại frozen threshold).
    """
    rng = np.random.default_rng(rng_seed)
    n = len(y)
    diffs = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, n, n)
        yb = y[idx]
        if metric == "auc":
            diffs[b] = _fast_auc(yb, v1[idx]) - _fast_auc(yb, v2[idx])
        elif metric == "f1":
            diffs[b] = _f1(yb, v1[idx]) - _f1(yb, v2[idx])
        else:
            diffs[b] = _acer(yb, v1[idx]) - _acer(yb, v2[idx])
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return float(diffs.mean()), float(lo), float(hi)


def _f1(y, pred):
    tp = ((pred == 1) & (y == 1)).sum(); fp = ((pred == 1) & (y == 0)).sum()
    fn = ((pred == 0) & (y == 1)).sum()
    return 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0


def _acer(y, pred):
    tp = ((pred == 1) & (y == 1)).sum(); fp = ((pred == 1) & (y == 0)).sum()
    fn = ((pred == 0) & (y == 1)).sum(); tn = ((pred == 0) & (y == 0)).sum()
    ap = fn / (fn + tp) if (fn + tp) else 0.0
    bp = fp / (fp + tn) if (fp + tn) else 0.0
    return (ap + bp) / 2


# Danh sách điều kiện: clean + 16 mức suy giảm (khớp eval_degradation_grid).
CONDITIONS = [
    ("clean", "-"),
    ("jpeg", "90"), ("jpeg", "70"), ("jpeg", "50"), ("jpeg", "30"),
    ("resize", "75"), ("resize", "50"), ("resize", "25"),
    ("blur", "light"), ("blur", "medium"), ("blur", "strong"),
    ("noise", "low"), ("noise", "medium"), ("noise", "high"),
    ("brightness", "dark"), ("brightness", "normal"), ("brightness", "bright"),
]
DEG_PREFIX = {
    "baseline": {"jpeg": "E02", "resize": "E03", "blur": "E04",
                 "noise": "E05", "brightness": "E06"},
    "robust": {"jpeg": "E08", "resize": "E09", "blur": "E10",
               "noise": "E11", "brightness": "E12"},
}


def _predictions_path(tag: str, condition: str, severity: str, seed: int):
    if condition == "clean":
        model = "E01_baseline" if tag == "baseline" else "E07_robust"
        return RAW / f"{model}_seed{seed}_clean_predictions.csv"
    prefix = DEG_PREFIX[tag][condition]
    return RAW / f"{prefix}_{condition}{severity}_seed{seed}_predictions.csv"


def bootstrap_ci(seeds: list[int], B: int = 5000) -> None:
    """Paired bootstrap 95% CI cho delta = baseline - robust, trên clean + 16 suy giảm.

    Quy ước dấu (delta = baseline - robust):
      dF1  < 0  -> robust F1 CAO hơn (tốt hơn)
      dACER > 0 -> robust ACER THẤP hơn (tốt hơn)
      dAUC < 0  -> robust AUC CAO hơn (tốt hơn)
    """
    print(f"\n=== PAIRED BOOTSTRAP 95% CI (B={B}, delta = baseline - robust) ===")
    rows = []
    for seed in seeds:
        for condition, severity in CONDITIONS:
            pb = _predictions_path("baseline", condition, severity, seed)
            pr = _predictions_path("robust", condition, severity, seed)
            if not pb.is_file() or not pr.is_file():
                print(f"  seed {seed} {condition}{severity}: thiếu file, bỏ qua")
                continue
            db = pd.read_csv(pb)
            dr = pd.read_csv(pr)
            if not (db["path"].values == dr["path"].values).all():
                print(f"  seed {seed} {condition}{severity}: thứ tự mẫu khác, bỏ qua")
                continue
            y = db["label"].values.astype(int)
            for metric in ("f1", "acer", "auc"):
                if metric == "auc":
                    v1 = db["probability_spoof"].values.astype(float)
                    v2 = dr["probability_spoof"].values.astype(float)
                else:
                    v1 = db["prediction"].values.astype(int)
                    v2 = dr["prediction"].values.astype(int)
                m, lo, hi = paired_bootstrap_ci(y, v1, v2, metric, B=B)
                rows.append({
                    "seed": seed, "condition": condition, "severity": severity,
                    "metric": metric, "delta_mean": round(m, 5),
                    "ci_low": round(lo, 5), "ci_high": round(hi, 5),
                })
        print(f"  seed {seed}: xong {len(CONDITIONS)} điều kiện")
    out = OUT / "bootstrap_multiseed.csv"
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"  -> đã lưu: {out}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", nargs="+", type=int,
                        default=[123, 456, 789, 101, 202])
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    clean_summary(args.seeds)
    degradation_summary(args.seeds)
    bootstrap_ci(args.seeds)


if __name__ == "__main__":
    main()
