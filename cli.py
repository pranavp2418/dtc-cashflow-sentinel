import argparse,json
from sentinel.engine import plan,run_evals
from sentinel.integrations import read_sheet_dataset,claude_executive_summary
p=argparse.ArgumentParser(description="DTC CashFlow Sentinel simulation")
p.add_argument("--scenario",default="base",choices=["base","inventory","sales","ads"])
p.add_argument("--apy",type=float,default=4.25);p.add_argument("--buffer",type=float,default=5000)
p.add_argument("--sheet-id",help="Optional authorized Google Sheet ID")
p.add_argument("--claude",action="store_true",help="Optional Claude evidence presentation (requires env credentials)")
p.add_argument("--output",default="report.json")
a=p.parse_args()
custom=read_sheet_dataset(a.sheet_id) if a.sheet_id else None
report=plan(a.scenario,a.apy,a.buffer,custom=custom)
if custom: report["source"]="Authorized user-provided Sheets data (simulation only)"
if a.claude: report["model_presentation"]=claude_executive_summary(report)
report["evaluations"]=run_evals()
with open(a.output,"w") as f: json.dump(report,f,indent=2)
print("Wrote",a.output)
