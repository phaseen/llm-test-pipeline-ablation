"""pytest plugin: replace one function of an installed module with a mutated version.

Loaded with `-p mutplug`. Reads MUT_MODULE (dotted module) and MUT_FILE (path of a file holding the
mutated function source). The function is re-defined inside the module's own namespace before any
test module is imported, so `from module import f` in a test sees the mutant.
"""
import importlib, os


def pytest_configure(config):
    mod = importlib.import_module(os.environ["MUT_MODULE"])
    src = open(os.environ["MUT_FILE"], encoding="utf-8").read()
    exec(compile(src, getattr(mod, "__file__", "<mutant>"), "exec"), mod.__dict__)
