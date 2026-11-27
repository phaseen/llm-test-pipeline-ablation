#!/usr/bin/env python3
"""Re-evaluate saved generated tests in data/raw without calling any model.

Use when evaluation failed (for example coverage missing in the Python that ran the study).
Keeps call and token counts from the original runs.jsonl row and replaces the measured fields.
Run it with the interpreter that has the subject libraries and coverage installed.
"""
import argparse, json
from pathlib import Path
import evaluate

KEEP = ("unit", "condition", "model", "calls", "repairs", "input_tokens", "output_tokens", "code_sha256")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="results/runs.jsonl")
    ap.add_argument("--out", default="results/runs_rescored.jsonl")
    ap.add_argument("--raw", default="data/raw")
    ap.add_argument("--units", default="data/units_pilot.json")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    units = {u["id"]: u for u in json.loads(Path(a.units).read_text())}
    rows = [json.loads(x) for x in Path(a.runs).read_text().splitlines() if x.strip()]
    out = Path(a.out)
    done = set()
    if out.exists():
        for x in out.read_text().splitlines():
            if x.strip():
                d = json.loads(x)
                done.add((d["model"], d["unit"], d["condition"]))
    for r in rows:
        if (r["model"], r["unit"], r["condition"]) in done:
            continue
        safe = r["model"].replace(":", "_")
        f = Path(a.raw) / safe / f"{r['unit']}__{r['condition']}.json"
        code = json.loads(f.read_text())["code"]
        m = evaluate.evaluate(units[r["unit"]], code, jobs=a.jobs)
        new = {k: r[k] for k in KEEP if k in r}
        new.update(m)
        with out.open("a") as fh:
            fh.write(json.dumps(new) + "\n")
        print(r["model"], r["unit"], r["condition"], m["n_accepted"], m["line_cov"], m["mutation_score"], flush=True)


if __name__ == "__main__":
    main()
