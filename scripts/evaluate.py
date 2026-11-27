"""Run generated tests against a unit and measure them: pass rate, coverage, mutation score.

Generated code is untrusted. It is statically screened (imports and calls) before it is executed,
runs in a temporary directory with a timeout, and is never given more than the standard library,
pytest and the library under test.
"""
import ast, json, os, re, subprocess, sys, tempfile, zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import mutate

HERE = Path(__file__).resolve().parent
ALLOWED = {"pytest", "math", "itertools", "functools", "collections", "operator", "string", "re", "typing",
           "decimal", "fractions", "statistics", "copy", "enum", "dataclasses"}
FORBIDDEN_CALLS = {"open", "exec", "eval", "compile", "__import__", "input", "breakpoint", "exit", "quit",
                   "globals", "locals", "vars", "setattr", "delattr"}
FORBIDDEN_ATTRS = {"system", "popen", "__subclasses__", "__builtins__", "__globals__", "rmtree", "remove",
                   "unlink", "rmdir", "environ", "getenv", "fork", "kill", "__import__"}
TIMEOUT = 60
MUT_TIMEOUT = 30


def resolve_file(unit: dict) -> str:
    """Units store the source file relative to site-packages; resolve it in the current environment."""
    import importlib.util
    f = Path(unit["file"])
    if f.is_absolute():
        return str(f)
    spec = importlib.util.find_spec(f.parts[0])
    return str(Path(next(iter(spec.submodule_search_locations)) ).parent / f)


def check_safe(code: str, unit: dict):
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"SyntaxError: {e}"
    top = unit["module"].split(".")[0]
    allowed = ALLOWED | {top}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] not in allowed:
                    return False, f"import {a.name} is not allowed"
        elif isinstance(n, ast.ImportFrom):
            if n.level or (n.module or "").split(".")[0] not in allowed:
                return False, f"import from {n.module} is not allowed"
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FORBIDDEN_CALLS:
            return False, f"call to {n.func.id} is not allowed"
        elif isinstance(n, ast.Attribute) and n.attr in FORBIDDEN_ATTRS:
            return False, f"attribute {n.attr} is not allowed"
        elif isinstance(n, ast.Name) and n.id == "__builtins__":
            return False, "__builtins__ is not allowed"
    return True, ""


def _env(extra=None):
    env = dict(os.environ)
    env.update({"PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"})
    env.pop("PYTEST_ADDOPTS", None)
    if extra:
        env.update(extra)
    return env


def run_pytest(workdir, args, env_extra=None, timeout=TIMEOUT, coverage_args=None):
    base = [sys.executable, "-m"]
    if coverage_args:
        base += ["coverage", "run", "--branch"] + coverage_args + ["-m"]
    cmd = base + ["pytest", "-q", "-p", "no:cacheprovider", "--tb=short", "-rA", "--disable-warnings"] + list(args)
    try:
        p = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=timeout, env=_env(env_extra))
        return p.returncode, p.stdout + p.stderr
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT"


def passed_ids(output: str):
    return set(re.findall(r"^PASSED (\S+)", output, flags=re.M))


def quick_run(unit: dict, code: str):
    """One run of the whole generated file; used by the repair loop."""
    ok, why = check_safe(code, unit)
    if not ok:
        return {"all_passed": False, "output": "REJECTED: " + why, "n_passed": 0}
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "test_generated.py").write_text(code)
        rc, out = run_pytest(tmp, ["test_generated.py"])
    return {"all_passed": rc == 0, "output": out[-3000:], "n_passed": len(passed_ids(out))}


def _span_cov(f, span):
    ex = set(f.get("executed_lines", [])) & span
    miss = set(f.get("missing_lines", [])) & span
    line = len(ex) / (len(ex) + len(miss)) if (ex or miss) else None
    eb = [b for b in f.get("executed_branches", []) if b[0] in span]
    mb = [b for b in f.get("missing_branches", []) if b[0] in span]
    branch = len(eb) / (len(eb) + len(mb)) if (eb or mb) else None
    return line, branch


def evaluate(unit: dict, code: str, jobs: int = 4, max_mutants: int = 30):
    unit = dict(unit, file=resolve_file(unit))
    res = {"n_collected": 0, "n_accepted": 0, "n_flaky": 0, "line_cov": None, "branch_cov": None,
           "n_mutants": 0, "killed": 0, "mutation_score": 0.0, "unsafe": False, "error": ""}
    ok, why = check_safe(code, unit)
    if not ok:
        res.update(unsafe=True, error=why)
        return res
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "test_generated.py").write_text(code)
        runs, first_out = [], ""
        for i in range(3):
            rc, out = run_pytest(tmp, ["test_generated.py"])
            runs.append(passed_ids(out))
            if i == 0:
                first_out = out
        res["n_collected"] = len(re.findall(r"^(?:PASSED|FAILED|ERROR) ", first_out, flags=re.M))
        accepted = sorted(set.intersection(*runs))
        res["n_accepted"] = len(accepted)
        res["n_flaky"] = len(set.union(*runs)) - len(accepted)
        if not accepted:
            res["line_cov"] = res["branch_cov"] = 0.0
            return res

        # coverage of the unit's body by the accepted tests only
        data = Path(tmp, ".cov")
        run_pytest(tmp, accepted, coverage_args=[f"--data-file={data}", f"--include={unit['file']}"])
        subprocess.run([sys.executable, "-m", "coverage", "json", f"--data-file={data}", "-o",
                        str(Path(tmp, "cov.json"))], cwd=tmp, capture_output=True, text=True, timeout=TIMEOUT)
        try:
            files = json.loads(Path(tmp, "cov.json").read_text())["files"]
            f = files.get(unit["file"]) or (next(iter(files.values())) if len(files) == 1 else {})
            span = set(range(unit["body_start"], unit["end_lineno"] + 1))
            res["line_cov"], res["branch_cov"] = _span_cov(f, span)
        except Exception as e:  # keep the run; record why coverage is missing
            res["error"] += f" coverage: {e}"

        # mutation score
        muts = mutate.mutants(unit["original_source"], max_mutants, seed=zlib.crc32(unit["id"].encode()))
        res["n_mutants"] = len(muts)
        env_base = {"MUT_MODULE": unit["module"],
                    "PYTHONPATH": str(HERE) + os.pathsep + os.environ.get("PYTHONPATH", "")}
        ident = Path(tmp, "mut_identity.py")
        ident.write_text(unit["original_source"])
        rc, out = run_pytest(tmp, ["-p", "mutplug"] + accepted, {**env_base, "MUT_FILE": str(ident)}, MUT_TIMEOUT)
        if rc != 0:
            res["error"] += " mutation harness baseline failed"
            res["n_mutants"] = 0
            return res

        def one(item):
            i, (_, src) = item
            p = Path(tmp, f"mut_{i}.py")
            p.write_text(src)
            rc, _ = run_pytest(tmp, ["-p", "mutplug"] + accepted, {**env_base, "MUT_FILE": str(p)}, MUT_TIMEOUT)
            return rc != 0  # failed, errored or timed out: the mutant is killed

        with ThreadPoolExecutor(max_workers=jobs) as ex:
            killed = list(ex.map(one, enumerate(muts)))
        res["killed"] = sum(killed)
        res["mutation_score"] = res["killed"] / len(muts) if muts else 0.0
    return res
