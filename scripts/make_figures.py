#!/usr/bin/env python3
"""Draw the paper's figures from results/paper_numbers.json (written by make_tables.py through osaudit run).

Writes paper/figures/fig_mutation.pdf, fig_tradeoff.pdf and fig_forest.pdf. Needs matplotlib.
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

matplotlib.rcParams.update({"pdf.fonttype": 42, "font.size": 8, "axes.spines.top": False,
                            "axes.spines.right": False, "font.family": "serif"})
NUMS = json.loads(Path("results/paper_numbers.json").read_text())
OUT = Path("paper/figures")
OUT.mkdir(parents=True, exist_ok=True)
MODELS = [("nova", "Nova Lite", "#d9822b"), ("sonnet", "Claude Sonnet", "#2b6cb0")]
CONDS = ["A", "B", "C", "D"]
LABELS = {"A": "One-shot", "B": "Plan", "C": "Repair", "D": "Plan + repair"}


def fig_mutation():
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    w = 0.38
    for k, (key, name, col) in enumerate(MODELS):
        xs = [i + (k - 0.5) * w for i in range(4)]
        ys = [NUMS["cond"][key][c]["mut"] for c in CONDS]
        lo = [y - NUMS["cond"][key][c]["mut_lo"] for y, c in zip(ys, CONDS)]
        hi = [NUMS["cond"][key][c]["mut_hi"] - y for y, c in zip(ys, CONDS)]
        ax.bar(xs, ys, w, color=col, label=name, yerr=[lo, hi], capsize=2, error_kw={"lw": 0.8})
    ax.set_xticks(range(4))
    ax.set_xticklabels([LABELS[c] for c in CONDS], rotation=15)
    ax.set_ylabel("Mutation score")
    ax.set_ylim(0.4, 1.12)
    ax.legend(frameon=False, loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "fig_mutation.pdf")
    plt.close(fig)


def fig_tradeoff():
    fig, ax = plt.subplots(figsize=(3.4, 2.4))
    for key, name, col in MODELS:
        xs = [NUMS["cond"][key][c]["tokens_per_accepted"] for c in CONDS]
        ys = [NUMS["cond"][key][c]["mut"] for c in CONDS]
        ax.plot(xs, ys, "-", color=col, lw=0.6, alpha=0.5)
        ax.scatter(xs, ys, color=col, s=26, label=name, zorder=3)
        for c, x, y in zip(CONDS, xs, ys):
            ax.annotate(c, (x, y), textcoords="offset points", xytext=(4, 4), fontsize=7)
    ax.set_xscale("log")
    ax.set_xlabel("Tokens per accepted test (log scale)")
    ax.set_ylabel("Mutation score")
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(OUT / "fig_tradeoff.pdf")
    plt.close(fig)


def fig_forest():
    contrasts = ["B_A", "C_A", "D_A", "D_B", "D_C"]
    names = {"B_A": "Plan vs one-shot (B$-$A)", "C_A": "Repair vs one-shot (C$-$A)",
             "D_A": "Both vs one-shot (D$-$A)", "D_B": "Both vs plan (D$-$B)", "D_C": "Both vs repair (D$-$C)"}
    fig, ax = plt.subplots(figsize=(3.6, 2.8))
    n = len(contrasts)
    for k, (key, name, col) in enumerate(MODELS):
        for i, c in enumerate(contrasts):
            d = NUMS["diff"][key][c]
            y = n - i + (0.16 if k == 0 else -0.16)
            ax.plot([d["mut_lo"], d["mut_hi"]], [y, y], color=col, lw=1.4)
            ax.scatter([d["mut"]], [y], color=col, s=16, zorder=3, label=name if i == 0 else None)
    ax.axvline(0, color="black", lw=0.7)
    ax.axvline(0.10, color="gray", lw=0.7, ls="--")
    ax.set_yticks([n - i for i in range(n)])
    ax.set_yticklabels([names[c] for c in contrasts])
    ax.set_xlabel("Mutation score difference (95% CI)")
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.35, 1.0), ncol=2)
    fig.tight_layout()
    fig.savefig(OUT / "fig_forest.pdf")
    plt.close(fig)


def fig_perunit():
    import random
    rows = [json.loads(x) for x in Path("results/runs_all.jsonl").read_text().splitlines() if x.strip()]
    ids = {"nova": "us.amazon.nova-lite-v1:0", "sonnet": "us.anthropic.claude-sonnet-5"}
    rng = random.Random(3)
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.9), sharey=True)
    for ax, (key, name, col) in zip(axes, MODELS):
        a = {r["unit"]: r["mutation_score"] for r in rows if r["model"] == ids[key] and r["condition"] == "A"}
        d = {r["unit"]: r["mutation_score"] for r in rows if r["model"] == ids[key] and r["condition"] == "D"}
        xs = [a[u] + rng.uniform(-0.015, 0.015) for u in a]
        ys = [d[u] + rng.uniform(-0.015, 0.015) for u in a]
        ax.plot([0, 1], [0, 1], color="gray", lw=0.7, ls="--")
        ax.scatter(xs, ys, color=col, s=14, alpha=0.7)
        ax.set_title(name)
        ax.set_xlabel("One-shot (A)")
        ax.set_xlim(-0.05, 1.05)
        ax.set_ylim(-0.05, 1.05)
    axes[0].set_ylabel("Plan + repair (D)")
    fig.tight_layout()
    fig.savefig(OUT / "fig_perunit.pdf")
    plt.close(fig)


if __name__ == "__main__":
    fig_perunit()
    fig_mutation()
    fig_tradeoff()
    fig_forest()
    print("wrote", sorted(p.name for p in OUT.glob("*.pdf")))
