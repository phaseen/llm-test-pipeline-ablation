"""Known-answer tests for the harness. They use a mock model, so they cost nothing.

Run:  python -m pytest tests/test_harness.py -q
"""
import os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
os.environ["PYTHONPATH"] = str(HERE) + os.pathsep + os.environ.get("PYTHONPATH", "")

import evaluate, llm, mutate, pipeline, subjects  # noqa: E402

GOOD = '''import pytest
from toymod import clamp


def test_inside():
    assert clamp(5, 0, 10) == 5


def test_below():
    assert clamp(-1, 0, 10) == 0


def test_above():
    assert clamp(11, 0, 10) == 10


def test_bounds():
    assert clamp(0, 0, 10) == 0
    assert clamp(10, 0, 10) == 10


def test_invalid_interval():
    with pytest.raises(ValueError):
        clamp(1, 5, 0)


def test_degenerate_interval():
    assert clamp(5, 5, 5) == 5
'''
BAD = '''

def test_wrong_expectation():
    assert clamp(5, 0, 3) == 99
'''


def responder(prompt, ctx):
    if ctx["stage"] == "plan":
        return "1. value inside the interval\n2. below\n3. above\n4. invalid interval"
    if ctx["stage"] == "generate":
        return "```python\n" + GOOD + BAD + "```"
    return "```python\n" + GOOD + "```"  # repair removes the wrong test


def unit():
    return subjects.select(["toymod"], 1)[0]


def test_unit_selection():
    u = unit()
    assert u["id"] == "toymod.clamp" and u["body_start"] > u["lineno"]


def test_condition_call_counts():
    u = unit()
    for cond, calls, repairs in (("A", 1, 0), ("B", 2, 0), ("C", 2, 1), ("D", 3, 1)):
        _, got, rep = pipeline.run_condition(cond, u, llm.Mock(responder))
        assert (len(got), rep) == (calls, repairs), cond


def test_evaluation_measures():
    u = unit()
    code, _, _ = pipeline.run_condition("C", u, llm.Mock(responder))
    m = evaluate.evaluate(u, code, jobs=2)
    assert m["n_accepted"] == 6 and m["n_flaky"] == 0
    assert m["line_cov"] == 1.0
    # 3 of the 7 mutants are equivalent or cosmetic (x <= lo, x >= hi, the error message text)
    assert m["n_mutants"] == 7 and m["killed"] == 4, m


def test_failing_test_is_not_accepted():
    u = unit()
    code, _, _ = pipeline.run_condition("A", u, llm.Mock(responder))  # contains the wrong test
    m = evaluate.evaluate(u, code, jobs=2)
    assert m["n_collected"] == 7 and m["n_accepted"] == 6


def test_unsafe_code_is_rejected_not_run():
    u = unit()
    m = evaluate.evaluate(u, "import os\nos.system('echo no')\n")
    assert m["unsafe"] and m["n_accepted"] == 0


def test_mutants_are_distinct_and_valid():
    u = unit()
    ms = mutate.mutants(u["original_source"])
    assert len({s for _, s in ms}) == len(ms) >= 5
    assert all(compile(s, "<m>", "exec") for _, s in ms)


def test_budget_cap(tmp_path):
    b = llm.Budget(tmp_path / "c.json", 2)
    b.spend(); b.spend()
    try:
        b.spend()
        assert False, "cap not enforced"
    except llm.BudgetExceeded:
        pass
    assert llm.Budget(tmp_path / "c.json", 2).n == 2  # counter survives a restart
