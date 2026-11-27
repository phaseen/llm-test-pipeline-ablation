"""Model backends: Amazon Bedrock (Converse API) and an offline mock for harness tests.

Every real call goes through a Budget that persists its counter on disk, so the cap holds across
restarts. Nothing is invented: a failed call raises and is recorded as missing, never replaced.
"""
import json, time
from pathlib import Path


class BudgetExceeded(RuntimeError):
    pass


class Budget:
    def __init__(self, path, cap):
        self.path, self.cap = Path(path), cap
        self.n = json.loads(self.path.read_text())["calls"] if self.path.exists() else 0

    def spend(self):
        if self.n >= self.cap:
            raise BudgetExceeded(f"call cap {self.cap} reached")
        self.n += 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"calls": self.n, "cap": self.cap}))


class Bedrock:
    def __init__(self, profile, region, model_id, budget, no_temperature=False, temperature=0.0, max_tokens=4000):
        import boto3
        from botocore.config import Config
        self.model_id, self.budget = model_id, budget
        self.no_temperature, self.temperature, self.max_tokens = no_temperature, temperature, max_tokens
        self.client = boto3.Session(profile_name=profile, region_name=region).client(
            "bedrock-runtime", config=Config(retries={"max_attempts": 8, "mode": "adaptive"}, read_timeout=180))

    def complete(self, prompt, ctx=None):
        self.budget.spend()
        cfg = {"maxTokens": self.max_tokens}
        if not self.no_temperature:
            cfg["temperature"] = self.temperature
        t0 = time.time()
        resp = self.client.converse(modelId=self.model_id,
                                    messages=[{"role": "user", "content": [{"text": prompt}]}],
                                    inferenceConfig=cfg)
        text = "".join(b.get("text", "") for b in resp["output"]["message"]["content"])
        u = resp.get("usage", {})
        return {"text": text, "input_tokens": u.get("inputTokens", 0), "output_tokens": u.get("outputTokens", 0),
                "latency_seconds": round(time.time() - t0, 2)}


class Mock:
    """Deterministic stand-in: responder(prompt, ctx) -> text. Used only to test the harness."""

    def __init__(self, responder, model_id="mock"):
        self.responder, self.model_id, self.n = responder, model_id, 0

    def complete(self, prompt, ctx=None):
        self.n += 1
        text = self.responder(prompt, ctx or {})
        return {"text": text, "input_tokens": len(prompt) // 4, "output_tokens": len(text) // 4, "latency_seconds": 0.0}
