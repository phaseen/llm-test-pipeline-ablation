#!/usr/bin/env python3
"""Write LaTeX tables and a numbers file for the paper from results/runs_all.jsonl.

Every number in the paper's Results section comes from paper/tables.tex or paper/numbers.json.
Standard library only.
"""
import json, random
from collections import defaultdict
from pathlib import Path

RUNS = Path("results/runs_all.jsonl")
OUT = Path("paper")
NAMES = {"us.amazon.nova-lite-v1:0": "Nova Lite", "us.anthropic.claude-sonnet-5": "Claude Sonnet"}
CONDS = ["A", "B", "C", "D"]


def boot(vals, n=4000, seed=7):
    rng = random.Random(seed)
    m = sorted(sum(rng.choices(vals, k=len(vals))) / len(vals) for _ in range(n))
    return sum(vals) / len(vals), m[int(0.025 * n)], m[int(0.975 * n) - 1]


def main():
    rows = [json.loads(x) for x in RUNS.read_text().splitlines() if x.strip()]
    by = defaultdict(dict)
    for r in rows:
        by[(r["model"], r["condition"])][r["unit"]] = r
    models = sorted({k[0] for k in by}, key=lambda m: list(NAMES).index(m))
    nums = {"n_runs": len(rows), "n_units": len({r["unit"] for r in rows}),
            "unsafe_runs": sum(bool(r["unsafe"]) for r in rows),
            "zero_accepted_runs": sum(r["n_accepted"] == 0 for r in rows)}
    mut = [r["n_mutants"] for r in rows]
    nums["median_mutants"] = sorted(mut)[len(mut) // 2]
    nums["units_with_fewer_than_5_mutants"] = len({r["unit"] for r in rows if r["n_mutants"] < 5})

    t1 = ["\\begin{table}[t]", "\\centering", "\\small",
          "\\begin{tabular}{@{}llrrrrrr@{}}", "\\toprule",
          "Model & Cond. & Accepted & Line cov. & Branch cov. & Mutation score [95\\% CI] & Calls & Tokens/accepted\\\\",
          "\\midrule"]
    t2 = ["\\begin{table}[t]", "\\centering", "\\small", "\\begin{tabular}{@{}llrr@{}}", "\\toprule",
          "Model & Contrast & Mutation score difference [95\\% CI] & Accepted tests difference [95\\% CI]\\\\",
          "\\midrule"]
    pairs = [("B", "A"), ("C", "A"), ("D", "A"), ("D", "B"), ("D", "C")]
    for mi, m in enumerate(models):
        for c in CONDS:
            d = by[(m, c)]
            def mean(k):
                v = [r[k] for r in d.values() if r.get(k) is not None]
                return sum(v) / len(v)
            ms, lo, hi = boot([r["mutation_score"] for r in d.values()])
            tok = sum(r["input_tokens"] + r["output_tokens"] for r in d.values())
            acc = sum(r["n_accepted"] for r in d.values())
            nums[f"{NAMES[m]}|{c}"] = {"accepted": mean("n_accepted"), "line": mean("line_cov"),
                                       "branch": mean("branch_cov"), "mut": ms, "mut_lo": lo, "mut_hi": hi,
                                       "calls": mean("calls"), "tokens_per_accepted": tok / acc if acc else None,
                                       "n": len(d)}
            t1.append(f"{NAMES[m] if c == 'A' else ''} & {c} & {mean('n_accepted'):.1f} & {mean('line_cov'):.2f} & "
                      f"{mean('branch_cov'):.2f} & {ms:.2f} [{lo:.2f}, {hi:.2f}] & {mean('calls'):.2f} & "
                      f"{tok / acc:.0f}\\\\")
        if mi < len(models) - 1:
            t1.append("\\midrule")
        for x, y in pairs:
            common = [u for u in by[(m, x)] if u in by[(m, y)]]
            dm = [by[(m, x)][u]["mutation_score"] - by[(m, y)][u]["mutation_score"] for u in common]
            da = [by[(m, x)][u]["n_accepted"] - by[(m, y)][u]["n_accepted"] for u in common]
            a, alo, ahi = boot(dm)
            b, blo, bhi = boot(da)
            nums[f"diff|{NAMES[m]}|{x}-{y}"] = {"mut": a, "mut_lo": alo, "mut_hi": ahi,
                                               "acc": b, "acc_lo": blo, "acc_hi": bhi, "n": len(common)}
            t2.append(f"{NAMES[m] if (x, y) == pairs[0] else ''} & {x}$-${y} & {a:+.3f} [{alo:+.3f}, {ahi:+.3f}] & "
                      f"{b:+.2f} [{blo:+.2f}, {bhi:+.2f}]\\\\")
        if mi < len(models) - 1:
            t2.append("\\midrule")
    t1 += ["\\bottomrule", "\\end{tabular}",
           "\\caption{Mean per unit over 36 units. Accepted: tests that passed three of three reruns. Coverage is of the "
           "function body by accepted tests. Calls: model calls per unit. Tokens/accepted: input plus output tokens "
           "divided by accepted tests, summed over units.}", "\\label{tab:main}", "\\end{table}"]
    t2 += ["\\bottomrule", "\\end{tabular}",
           "\\caption{Paired per-unit differences between conditions (36 pairs each). Intervals are bootstrap 95\\% "
           "intervals over units.}", "\\label{tab:paired}", "\\end{table}"]
    OUT.mkdir(exist_ok=True)
    (OUT / "tables.tex").write_text("\n".join(t1) + "\n\n" + "\n".join(t2) + "\n")
    (OUT / "numbers.json").write_text(json.dumps(nums, indent=1))
    print(json.dumps({k: v for k, v in nums.items() if "|" not in k}, indent=1))
    for k in nums:
        if k.startswith("diff|"):
            v = nums[k]
            print(k, f"mut {v['mut']:+.3f} [{v['mut_lo']:+.3f},{v['mut_hi']:+.3f}] acc {v['acc']:+.2f} [{v['acc_lo']:+.2f},{v['acc_hi']:+.2f}]")
    for k in nums:
        if "|" in k and not k.startswith("diff|"):
            v = nums[k]
            print(k, "tok/acc", None if v["tokens_per_accepted"] is None else round(v["tokens_per_accepted"]))


if __name__ == "__main__":
    main()
