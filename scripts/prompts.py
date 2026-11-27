"""Prompts for the stages of the test-generation pipeline. Kept in one file so they can be cited and audited."""

PLAN = """You are a software test engineer. Below is a Python function from the library `{module}`.

```python
{source}
```

First list the testable obligations stated or implied by its documentation, one per line.
Then give a test plan: a numbered list of test cases, each with the input and the expected result or
behavior, including edge cases and error cases. Do not write code. Do not assume behavior that the
documentation does not state."""

GENERATE = """Write a pytest test file for the function `{name}` from `{module}`.

Function:
```python
{source}
```
{plan_block}
Rules:
- Import the function with: from {module} import {name}
- Use only pytest and the Python standard library.
- Each test must be deterministic, with fixed inputs and exact expected values.
- Do not read or write files, use the network, or call random or time.
- Return the complete test file in a single ```python code block and nothing else."""

PLAN_BLOCK = """
Test plan to implement:
{plan}
"""

REPAIR = """The test file below was run against `{name}` from `{module}`. Some tests failed or errored.

Function:
```python
{source}
```

Test file:
```python
{code}
```

Pytest output:
```
{output}
```

Fix the test file. Correct tests that expect behavior the function does not have, keep tests that pass,
and do not change the function. Return the complete corrected test file in a single ```python code block
and nothing else."""
