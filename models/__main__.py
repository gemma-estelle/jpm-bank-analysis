"""python3 -m models   -> lists every model and runs each with its defaults (a quick smoke test)."""
import json

from models import list_models, run_model

for spec in list_models():
    out = run_model(spec["name"])
    print(f"\n== {spec['name']} ==\n{spec['description']}")
    print(json.dumps(out["table"][:3], indent=1, default=str), f"... ({len(out['table'])} rows)")
