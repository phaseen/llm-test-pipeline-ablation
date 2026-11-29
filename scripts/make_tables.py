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
KEY = {"Nova Lite": "nova", "Claude Sonnet": "sonnet"}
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

    t1 = ["\\begin{table}[t]", "\\centering", "\\footnotesize\\setlength{\\tabcolsep}{3pt}",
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
            nums.setdefault("cond", {}).setdefault(KEY[NAMES[m]], {})[c] = {"accepted": mean("n_accepted"), "line": mean("line_cov"),
                                       "branch": mean("branch_cov"), "mut": ms, "mut_lo": lo, "mut_hi": hi,
                                       "calls": mean("calls"), "tokens_per_accepted": round(tok / acc) if acc else None,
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
            nums.setdefault("diff", {}).setdefault(KEY[NAMES[m]], {})[f"{x}_{y}"] = {"mut": a, "mut_lo": alo, "mut_hi": ahi,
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
    for m in models:
        key = KEY[NAMES[m]]
        a_ = {r["unit"]: r["mutation_score"] for r in by[(m, "A")].values()}
        d_ = {r["unit"]: r["mutation_score"] for r in by[(m, "D")].values()}
        nums.setdefault("perunit", {})[key] = {
            "up": sum(d_[u] > a_[u] + 1e-9 for u in a_), "same": sum(abs(d_[u] - a_[u]) < 1e-9 for u in a_),
            "down": sum(d_[u] < a_[u] - 1e-9 for u in a_)}
    OUT.mkdir(exist_ok=True)

    LIBS = [("toolz", "toolz"), ("more_itertools", "more-itertools"), ("boltons", "boltons")]
    t3 = ["\\begin{table}[t]", "\\centering", "\\footnotesize\\setlength{\\tabcolsep}{4pt}",
          "\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule",
          "Model & Library & Units & A & B & C & D\\\\", "\\midrule"]
    t4 = ["\\begin{table}[t]", "\\centering", "\\footnotesize\\setlength{\\tabcolsep}{4pt}",
          "\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule",
          "Model & Cond. & 0 repairs & 1 & 2 & 3 (limit) & Mean repairs\\\\", "\\midrule"]
    t5 = ["\\begin{table}[t]", "\\centering", "\\footnotesize\\setlength{\\tabcolsep}{4pt}",
          "\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule",
          "Model & Cond. & All tests pass & Share accepted & Refused file & No accepted test & Score at ceiling\\\\",
          "\\midrule"]
    for mi, m in enumerate(models):
        key = KEY[NAMES[m]]
        for L, Lname in LIBS:
            cells = []
            for c in CONDS:
                d = [r for r in by[(m, c)].values() if r["unit"].split(".")[0] == L]
                nums.setdefault("lib", {}).setdefault(key, {}).setdefault(L, {})[c] = {
                    "mut_pt": round(100 * sum(r["mutation_score"] for r in d) / len(d)), "n": len(d)}
                cells.append(f"{nums['lib'][key][L][c]['mut_pt']}")
            n_units = nums["lib"][key][L]["A"]["n"]
            t3.append(f"{NAMES[m] if L == 'toolz' else ''} & {Lname} & {n_units} & " + " & ".join(cells) + "\\\\")
        for c in CONDS:
            d = list(by[(m, c)].values())
            allpass = sum(1 for r in d if r["n_collected"] > 0 and r["n_accepted"] == r["n_collected"])
            shares = [r["n_accepted"] / r["n_collected"] for r in d if r["n_collected"] > 0]
            rep = {f"r{k}": sum(1 for r in d if r["repairs"] == k) for k in range(4)}
            rep["mean"] = sum(r["repairs"] for r in d) / len(d)
            nums.setdefault("rep", {}).setdefault(key, {})[c] = rep
            out = {"allpass": allpass, "share_pt": round(100 * sum(shares) / len(shares)), "unsafe": sum(bool(r["unsafe"]) for r in d),
                   "zeroacc": sum(r["n_accepted"] == 0 for r in d),
                   "ceiling": sum(r["mutation_score"] >= 0.999 for r in d)}
            nums.setdefault("out", {}).setdefault(key, {})[c] = out
            if c in ("C", "D"):
                t4.append(f"{NAMES[m] if c == 'C' else ''} & {c} & {rep['r0']} & {rep['r1']} & {rep['r2']} & {rep['r3']} "
                          f"& {rep['mean']:.2f}\\\\")
            t5.append(f"{NAMES[m] if c == 'A' else ''} & {c} & {allpass} & {out['share_pt']} & {out['unsafe']} & "
                      f"{out['zeroacc']} & {out['ceiling']}\\\\")
        if mi < len(models) - 1:
            for t in (t3, t4, t5):
                t.append("\\midrule")
    t3 += ["\\bottomrule", "\\end{tabular}",
           "\\caption{Mean mutation score by library, condition and model, in points out of 100. Units: functions drawn from each library.}",
           "\\label{tab:lib}", "\\end{table}"]
    t4 += ["\\bottomrule", "\\end{tabular}",
           "\\caption{Number of runs (of 36) that used 0, 1, 2 or 3 repairs, and the mean number of repairs per run.}",
           "\\label{tab:repair}", "\\end{table}"]
    t5 += ["\\bottomrule", "\\end{tabular}",
           "\\caption{Outcome of the generated test files, as run counts out of 36 except the share. All tests pass: every "
           "collected test was accepted. Share accepted: accepted divided by collected tests, in points out of 100, averaged over runs with at "
           "least one test. Refused file: rejected by the static screen or did not parse. Score at ceiling: mutation score of 1.0 (counts).}",
           "\\label{tab:outcome}", "\\end{table}"]
    (OUT / "tables_extra.tex").write_text("\n".join(t3) + "\n\n" + "\n".join(t4) + "\n\n" + "\n".join(t5) + "\n")
    (OUT / "tables.tex").write_text("\n".join(t1) + "\n\n" + "\n".join(t2) + "\n")
    nums["magnitude"] = {k: {kk: {kkk: abs(vvv) for kkk, vvv in vv.items()} for kk, vv in v.items()}
                         for k, v in nums["diff"].items()}
    flat = []

    def walk(prefix, obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if k not in ("magnitude", "provenance"):
                    walk(prefix + [str(k)], v)
        elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
            flat.append((".".join(prefix), obj))

    walk([], nums)
    lines = ["quantity,exact,rounded_1,rounded_2,rounded_3"]
    for key, val in flat:
        if isinstance(val, float):
            lines.append(f"{key},{val!r},{val:.1f},{val:.2f},{val:.3f}")
        else:
            lines.append(f"{key},{val},{val},{val},{val}")
    (Path("results") / "paper_values.csv").write_text("\n".join(lines) + "\n")
    print(json.dumps(nums, indent=1))

if __name__ == "__main__":
    main()
