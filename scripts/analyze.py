#!/usr/bin/env python3
"""Summaries with bootstrap intervals and paired differences against condition A.

Reads results/runs.jsonl (and data/prices.json when filled in). Writes results/summary.json,
results/table_conditions.csv and results/table_paired_vs_A.csv. Standard library only.
"""
import argparse, csv, json, random
from collections import defaultdict
from pathlib import Path

METRICS = ["n_accepted", "line_cov", "branch_cov", "mutation_score", "calls", "repairs", "input_tokens",
           "output_tokens"]


def boot_ci(vals, n=2000, seed=1):
    if not vals:
        return None, None, None
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(n))
    return sum(vals) / len(vals), means[int(0.025 * n)], means[int(0.975 * n) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="results/runs.jsonl")
    ap.add_argument("--prices", default="data/prices.json")
    ap.add_argument("--outdir", default="results")
    a = ap.parse_args()
    rows = [json.loads(x) for x in Path(a.runs).read_text().splitlines() if x.strip()]
    prices = json.loads(Path(a.prices).read_text()) if Path(a.prices).exists() else {}
    for r in rows:
        p = prices.get(r["model"], {})
        if p.get("input_per_1k") is not None and p.get("output_per_1k") is not None:
            r["cost_usd"] = r["input_tokens"] / 1000 * p["input_per_1k"] + r["output_tokens"] / 1000 * p["output_per_1k"]
    by = defaultdict(dict)
    for r in rows:
        by[(r["model"], r["condition"])][r["unit"]] = r
    models = sorted({k[0] for k in by})
    summary = {"conditions": {}, "paired_vs_A": {}, "cost_per_accepted_test": {}}
    cond_rows, pair_rows = [], []
    metrics = METRICS + (["cost_usd"] if any("cost_usd" in r for r in rows) else [])
    for m in models:
        for c in sorted(k[1] for k in by if k[0] == m):
            data = by[(m, c)]
            entry = {"n_units": len(data)}
            for k in metrics:
                vals = [r[k] for r in data.values() if r.get(k) is not None]
                mean, lo, hi = boot_ci(vals)
                entry[k] = {"mean": mean, "ci_low": lo, "ci_high": hi, "n": len(vals)}
            summary["conditions"][f"{m}|{c}"] = entry
            acc = sum(r["n_accepted"] for r in data.values())
            if "cost_usd" in metrics and acc:
                summary["cost_per_accepted_test"][f"{m}|{c}"] = sum(r.get("cost_usd", 0) for r in data.values()) / acc
            cond_rows.append({"model": m, "condition": c, "n_units": len(data),
                              **{f"{k}_mean": entry[k]["mean"] for k in metrics},
                              **{f"{k}_ci": f"[{entry[k]['ci_low']:.3f}, {entry[k]['ci_high']:.3f}]"
                                 if entry[k]["mean"] is not None else "" for k in ("line_cov", "branch_cov", "mutation_score")}})
            if c != "A" and (m, "A") in by:
                for k in ("n_accepted", "line_cov", "branch_cov", "mutation_score"):
                    diffs = [data[u][k] - by[(m, "A")][u][k] for u in data
                             if u in by[(m, "A")] and data[u].get(k) is not None and by[(m, "A")][u].get(k) is not None]
                    mean, lo, hi = boot_ci(diffs)
                    summary["paired_vs_A"][f"{m}|{c}|{k}"] = {"mean_diff": mean, "ci_low": lo, "ci_high": hi, "n": len(diffs)}
                    pair_rows.append({"model": m, "condition": c, "metric": k, "mean_diff": mean, "ci_low": lo,
                                      "ci_high": hi, "n_pairs": len(diffs)})
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    for name, rr in (("table_conditions.csv", cond_rows), ("table_paired_vs_A.csv", pair_rows)):
        if rr:
            with (out / name).open("w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(rr[0].keys()))
                w.writeheader()
                w.writerows(rr)
    print("Pilot decision rule: any component moves mutation score by >= 0.10 (paired)?")
    for k, v in summary["paired_vs_A"].items():
        if k.endswith("|mutation_score") and v["mean_diff"] is not None:
            flag = "YES" if abs(v["mean_diff"]) >= 0.10 else "no"
            print(f"  {k}: diff {v['mean_diff']:+.3f}  CI [{v['ci_low']:+.3f}, {v['ci_high']:+.3f}]  n={v['n']}  -> {flag}")


if __name__ == "__main__":
    main()
