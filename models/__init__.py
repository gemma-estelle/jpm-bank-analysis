"""Registry of every model, so a person or (later) an AI agent can see and call them the same way.

    from models import list_models, run_model
    list_models()                                  # name + description + params of each model
    run_model("deposit_pricing", {"banks": ["JPM", "WFC"]})

Every model module has:
    SPEC  - plain-language description: name, description, params (with defaults), returns
    run(params: dict) -> dict  with keys "table" (list of row dicts), "chart" (file path or None),
                               "takeaways" (list of sentences)
Rules: inputs only through params; data only through pipeline/load.py; same inputs -> same outputs.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # so "pipeline" imports work

from models.commercial_cib import deposit_pricing, liquidity_forecast  # noqa: E402
from models.fpa_strategy import budget_variance, strategy_scorecard  # noqa: E402

MODELS = {m.SPEC["name"]: m for m in
          (budget_variance, strategy_scorecard, deposit_pricing, liquidity_forecast)}


def list_models() -> list[dict]:
    return [m.SPEC for m in MODELS.values()]


def run_model(name: str, params: dict | None = None) -> dict:
    if name not in MODELS:
        raise ValueError(f"Unknown model {name!r}. Available: {', '.join(MODELS)}")
    return MODELS[name].run(params or {})
