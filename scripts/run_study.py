#!/usr/bin/env python3
"""Run the study: for each model, unit and condition, build tests, measure them, record everything.

Resumable (finished unit/condition/model triples are skipped). A hard cap on model calls is stored on
disk and enforced before every call. Run it from YOUR OWN (personal) AWS account:

  python scripts/run_study.py --expect-account <12-digit-account-id> \
      --region us-east-1 --models us.amazon.nova-lite-v1:0 --units data/units_pilot.json --max-calls 150

--profile <name> is optional. Without it the default credentials of your terminal are used (environment
variables or the default profile). The account id check applies either way.

Test the harness offline, with no model and no cost:

  python scripts/run_study.py --mock --units data/units_pilot.json --out results/mock_runs.jsonl
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

import evaluate, llm, pipeline


def account_check(profile, region, expect):
    import boto3
    ident = boto3.Session(profile_name=profile, region_name=region).client("sts").get_caller_identity()
    print("AWS account:", ident["Account"], "|", ident["Arn"])
    if ident["Account"] != expect:
        sys.exit("This account does not match --expect-account. Stopping before any model call.")


def mock_responder(prompt, ctx):
    u = ctx["unit"]
    if ctx["stage"] == "plan":
        return "1. The function is callable."
    return f"```python\nfrom {u['module']} import {u['name']}\n\n\ndef test_callable():\n    assert callable({u['name']})\n```"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--units", default="data/units_pilot.json")
    ap.add_argument("--conditions", nargs="+", default=list(pipeline.CONDITIONS))
    ap.add_argument("--models", nargs="+", default=["us.amazon.nova-lite-v1:0"])
    ap.add_argument("--no-temperature-models", nargs="*", default=["us.anthropic.claude-sonnet-5"])
    ap.add_argument("--profile")
    ap.add_argument("--region", default="us-east-1")
    ap.add_argument("--expect-account")
    ap.add_argument("--max-calls", type=int, default=150)
    ap.add_argument("--max-tokens", type=int, default=4000)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--out", default="results/runs.jsonl")
    ap.add_argument("--raw", default="data/raw")
    a = ap.parse_args()

    units = json.loads(Path(a.units).read_text())
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["unit"], r["condition"], r["model"]))

    budget = llm.Budget(out.parent / ("mock_call_count.json" if a.mock else "call_count.json"), a.max_calls)
    if not a.mock:
        if not a.expect_account:
            sys.exit("Real runs need --expect-account (the 12-digit id of YOUR OWN AWS account). "
                     "--profile is optional: without it, the default AWS credentials of your terminal are used.")
        account_check(a.profile, a.region, a.expect_account)

    for model in (["mock"] if a.mock else a.models):
        backend = llm.Mock(mock_responder) if a.mock else llm.Bedrock(
            a.profile, a.region, model, budget, no_temperature=model in a.no_temperature_models,
            max_tokens=a.max_tokens)
        for unit in units:
            for cond in a.conditions:
                key = (unit["id"], cond, model)
                if key in done:
                    continue
                try:
                    code, calls, repairs = pipeline.run_condition(cond, unit, backend)
                except llm.BudgetExceeded as e:
                    print("STOP:", e)
                    return
                except Exception as e:
                    print(f"ERROR {model} {unit['id']} {cond}: {e}")
                    continue
                m = evaluate.evaluate(unit, code, jobs=a.jobs)
                row = {"unit": unit["id"], "condition": cond, "model": model, "calls": len(calls),
                       "repairs": repairs, "input_tokens": sum(c["input_tokens"] for c in calls),
                       "output_tokens": sum(c["output_tokens"] for c in calls),
                       "code_sha256": hashlib.sha256(code.encode()).hexdigest()[:16], **m}
                safe = re.sub(r"[^A-Za-z0-9_.-]", "_", model)
                rawdir = Path(a.raw) / ("mock" if a.mock else safe)
                rawdir.mkdir(parents=True, exist_ok=True)
                (rawdir / f"{unit['id']}__{cond}.json").write_text(json.dumps({"code": code, "calls": calls}, indent=1))
                with out.open("a") as fh:
                    fh.write(json.dumps(row) + "\n")
                print(f"{model} {unit['id']} {cond}: calls={len(calls)} accepted={m['n_accepted']} "
                      f"line={m['line_cov']} mut={m['mutation_score']:.2f}")


if __name__ == "__main__":
    main()
