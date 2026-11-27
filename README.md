# Execution feedback and planning in LLM unit-test generation

Replication package for a study of which stages of an LLM unit-test generation pipeline matter
(planning, execution feedback, repair), measured on public Python libraries.

Status: harness complete and tested with a mock model. Pilot not yet run. See `STUDY_DESIGN.md`.

## Run it (needs Python 3.10 or later)

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    make test
    make units
    python scripts/run_study.py --expect-account YOUR_12_DIGIT_ACCOUNT_ID --region us-east-1 --models us.amazon.nova-lite-v1:0 --units data/units_pilot.json --max-calls 150

Add `--profile NAME` only if you want a named AWS profile; otherwise your terminal's default credentials are used.
    make analyze

`make test` runs 7 harness tests with a mock model and costs nothing. `make units` selects the 12 pilot
units with a fixed seed. The run refuses to start unless the account id matches `--expect-account`, and it
stops at the call cap. Fill in `data/prices.json` before `make analyze` if you want dollar costs.
Generated tests are screened (imports and calls) before they run, but they are untrusted code: run the
study in a throwaway environment.

## Layout

    STUDY_DESIGN.md         research questions, conditions, measures, decision rule (fixed before results)
    data/units_pilot.json   the 12 selected units (source, docstring, line spans)
    data/raw/               every prompt and response of every call, one file per unit and condition
    data/prices.json        token prices
    scripts/                subjects, pipeline, llm, evaluate, mutate, run_study, analyze
    tests/                  harness tests with a mock model
    results/runs.jsonl      one row per unit, condition and model
    results/summary.json    means, bootstrap intervals, paired differences
    paper/main.tex          the paper (results filled in only after the runs)

## License

Code: MIT. Data: CC BY 4.0. See `LICENSE`.
