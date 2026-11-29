# Which stages of an LLM unit-test generation pipeline matter? Study design (draft v0.1)

Status: design only. No model call has been made. Fixed before any result exists.

## Research questions

- RQ1. Does planning before generation raise the quality of LLM-generated unit tests?
- RQ2. Does executing the tests and repairing failures raise it further?
- RQ3. What does each component cost (model calls, tokens, dollars) per accepted test?
- RQ4. Are the answers the same for a strong and a low-cost model?

## Subjects (public, generic)

Pure-Python libraries with permissive licenses, no network or file I/O in the units tested:
`toolz` (BSD-3-Clause), `more-itertools` (MIT), `sortedcontainers` (Apache-2.0), `boltons`.
Unit of analysis: one public function or method with a docstring, deterministic, 5 to 60 lines.
The model sees only the unit's source and docstring, never the library's own tests.

Pilot: 12 units. Full study (only if the pilot passes its decision rule): 60 units.

## Conditions (same units, same model, same prompt style)

| Id | Condition | Max model calls per unit |
|---|---|---|
| A | one-shot generation | 1 |
| B | plan, then generate | 2 |
| C | generate, run, repair (up to 3 repairs) | 4 |
| D | plan, generate, run, repair (up to 3 repairs) | 5 |

Temperature fixed and recorded. Model id, prompts and raw responses are committed.

## Measures (all standard tools)

- Pass rate of generated tests on the original unit (pytest, 3 reruns to catch flaky tests).
- Line and branch coverage of the unit by the generated tests only (coverage.py).
- Mutation score of the generated tests on the unit (mutmut).
- Cost: calls, input and output tokens, dollars from the public price list.
- Accepted test: passes 3 of 3 reruns on the original unit.

## Threats stated up front

- The libraries' own tests are public and may be in the models' training data. Mitigation: show
  only source and docstring, and re-run a subset on identifier-renamed copies of the units.
- Small n. Report paired differences with bootstrap intervals, not significance claims.
- One programming language, four libraries, two models.

## Pilot decision rule (fixed now)

Proceed to the 60-unit study only if (i) the harness runs end to end on all 12 pilot units and
(ii) at least one component changes mutation score by 10 points or more on the paired comparison
with its interval reported. Otherwise stop and report the pilot as a negative result.

## Budget

Pilot, one model: at most 12 units x (1 + 2 + 4 + 5) = 144 model calls. Hard cap 150.
Tests run locally and cost nothing.

## Not in scope

No employer data, tools, services or internal methods. Only public libraries and standard tools.

## Deviations from this plan (recorded after the study)

The text above is the plan written before any model call. The study as run differs in these ways:
three libraries (toolz, more-itertools, boltons) and 36 units instead of four libraries and a 60-unit full study;
mutation scoring with the repository's own AST operators (scripts/mutate.py) instead of mutmut;
cost reported as tokens per accepted test, because no prices were recorded.
The conditions A to D, the accepted-test definition and the pilot decision rule are as planned.
