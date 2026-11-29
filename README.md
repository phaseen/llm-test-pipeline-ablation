# Execution feedback and planning in LLM unit-test generation

Replication package for the paper "Execution Feedback Beats Planning in LLM Unit-Test Generation: An Ablation
on 36 Public Python Functions" (`paper/main.tex`, compiled copy in `paper/main.pdf`).

The study asks which stages of an LLM unit-test generation pipeline earn their cost. It compares four
conditions on 36 public Python functions (toolz, more-itertools, boltons) with two models (Amazon Nova Lite and
Claude Sonnet, both through Amazon Bedrock):

| Condition | Stages | Model calls per function |
|---|---|---|
| A | one-shot generation | 1 |
| B | plan, then generate | 2 |
| C | generate, run, repair (up to three repairs) | at most 4 |
| D | plan, generate, run, repair | at most 5 |

Measures: accepted tests (pass three of three reruns), line and branch coverage of the function body,
mutation score over at most thirty mutants made by the repository's own AST operators, and tokens per accepted test.

## Where every number in the paper comes from

| Paper element | File that holds it | Script that produces it |
|---|---|---|
| One row per function, condition and model (288 rows) | `results/runs_all.jsonl` | `scripts/run_study.py`, `scripts/rescore.py` |
| Every table value, difference and count | `results/paper_numbers.json` | `scripts/make_tables.py` |
| The same values at the precision printed in the paper | `results/paper_values.csv` | `scripts/make_tables.py` |
| Tables 1 to 5 as LaTeX | `paper/tables.tex`, `paper/tables_extra.tex` | `scripts/make_tables.py` |
| Figures 2 to 4 | `paper/figures/*.pdf` | `scripts/make_figures.py` |
| Every prompt and model response | `data/raw/<model>/<function>__<condition>.json` | `scripts/run_study.py` |
| The 36 functions | `data/units_pilot.json` (12), `data/units_extra.json` (24) | `scripts/subjects.py` |

`osaudit.toml` configures [osaudit](https://github.com/ASSERT-KTH/osaudit), which checks that each number printed in
the paper traces to `results/paper_numbers.json`. Run `osaudit` at the repository root; it prints nothing when clean.

## Rebuild the tables, figures and checks (no model calls, no cost)

    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt matplotlib
    python scripts/make_tables.py > results/paper_numbers.json
    python scripts/make_figures.py
    python scripts/analyze.py --runs results/runs_all.jsonl --outdir results/all

`scripts/rescore.py` re-evaluates the saved generated tests in `data/raw` without calling any model. Run it with an
interpreter that has the three subject libraries, pytest and coverage installed.

## Re-run the models (needs an AWS account with access to both models)

    make test
    python scripts/run_study.py --expect-account YOUR_12_DIGIT_ACCOUNT_ID --region us-east-1 --models us.amazon.nova-lite-v1:0 us.anthropic.claude-sonnet-5 --units data/units_extra.json --out results/runs_extra.jsonl --max-calls 700

Add `--profile NAME` only for a named AWS profile. The run refuses to start unless the account id matches
`--expect-account` and stops at the call cap. `make test` runs 7 harness tests with a mock model and costs nothing.
Generated tests are screened (imports and calls) before they run, but they are untrusted code: run the study in a
throwaway environment.

## Layout

    STUDY_DESIGN.md         the plan written before any model call, with the deviations recorded at the end
    data/                   units (source, docstring, line spans) and every raw model call
    scripts/                subjects, pipeline, llm, prompts, evaluate, mutate, run_study, rescore, analyze, make_tables, make_figures
    tests/                  harness tests with a mock model
    results/                per-run results, aggregated numbers and the paper's values
    paper/                  LaTeX source, tables, figures and the compiled PDF
    osaudit.toml            number-tracing configuration

## License

Code: MIT. Data: CC BY 4.0. See `LICENSE`.
