PY ?= python

units:
	$(PY) scripts/subjects.py --n 12 --out data/units_pilot.json

test:
	$(PY) -m pytest tests/test_harness.py -q -p no:cacheprovider

mock:
	$(PY) scripts/run_study.py --mock --units data/units_pilot.json --out results/mock_runs.jsonl

analyze:
	$(PY) scripts/analyze.py
