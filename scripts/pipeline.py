"""The four pipeline conditions. Calls per unit: A 1, B 2, C at most 4, D at most 5.

A  one-shot generation
B  plan (requirement interpretation and test plan), then generate
C  generate, run, repair (up to 3 repairs)
D  plan, generate, run, repair (up to 3 repairs)
"""
import re

import evaluate
import prompts

CONDITIONS = {"A": {"plan": False, "repair": False}, "B": {"plan": True, "repair": False},
              "C": {"plan": False, "repair": True}, "D": {"plan": True, "repair": True}}
MAX_REPAIRS = 3


def extract_code(text: str) -> str:
    blocks = re.findall(r"```(?:python|py)?[ \t]*\n(.*?)```", text, flags=re.S)
    if blocks:
        return max(blocks, key=len).strip() + "\n"
    return text.strip() + "\n"


def run_condition(cond: str, unit: dict, llm, max_repairs: int = MAX_REPAIRS):
    cfg = CONDITIONS[cond]
    calls = []

    def ask(stage, prompt, rnd=0):
        r = llm.complete(prompt, {"stage": stage, "unit": unit, "cond": cond, "round": rnd})
        calls.append({"stage": stage, "round": rnd, "prompt": prompt, "text": r["text"],
                      "input_tokens": r["input_tokens"], "output_tokens": r["output_tokens"]})
        return r["text"]

    fmt = {"module": unit["module"], "name": unit["name"], "source": unit["shown_source"]}
    plan_block = ""
    if cfg["plan"]:
        plan = ask("plan", prompts.PLAN.format(**fmt))
        plan_block = prompts.PLAN_BLOCK.format(plan=plan.strip())
    code = extract_code(ask("generate", prompts.GENERATE.format(plan_block=plan_block, **fmt)))
    repairs = 0
    if cfg["repair"]:
        for k in range(max_repairs):
            q = evaluate.quick_run(unit, code)
            if q["all_passed"]:
                break
            repairs += 1
            code = extract_code(ask("repair", prompts.REPAIR.format(code=code, output=q["output"], **fmt), k + 1))
    return code, calls, repairs
