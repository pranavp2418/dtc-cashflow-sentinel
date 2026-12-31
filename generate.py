from sentinel.engine import plan,run_evals,SCENARIOS
import json
from pathlib import Path
out=Path("public/scenarios.json")
out.write_text(json.dumps({s:{**plan(s),"evaluations":run_evals()} for s in SCENARIOS},separators=(",",":")))
print("Wrote",out)
for s in SCENARIOS:
    p=plan(s)["metrics"]
    print(s,"shortfall",p["shortfall"],"sweep",p["sweep"],"yield30",p["yield30"],"discountSavings",p["discountSavings"],"minHeadroom",p["minHeadroom"])
