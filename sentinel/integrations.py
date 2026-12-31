"""Optional read-only Sheets and Claude adapters. No credentials are stored.
The public demo uses deterministic evidence summaries and requires no external API.
Run locally with explicitly authorized credentials only."""
import json, os, urllib.request, urllib.parse
from .engine import plan

def fetch_sheet_values(sheet_id, range_name, token=None):
    """Fetch an authorized sheet range using Sheets API v4 (read-only token)."""
    token=token or os.environ.get("GOOGLE_SHEETS_TOKEN")
    if not token: raise RuntimeError("Set a Google OAuth access token with spreadsheets.readonly scope.")
    url="https://sheets.googleapis.com/v4/spreadsheets/"+urllib.parse.quote(sheet_id,safe="")+"/values/"+urllib.parse.quote(range_name,safe="")
    req=urllib.request.Request(url,headers={"Authorization":"Bearer "+token})
    with urllib.request.urlopen(req,timeout=15) as r: return json.load(r).get("values",[])

def claude_executive_summary(report, key=None, model=None):
    """Optional LLM presentation layer: cannot modify any decision/amount.
    Only accepts a bounded structured list of evidence identifiers; narrative is generated
    from authoritative evidence, not hidden model reasoning or invented calculations."""
    key=key or os.environ.get("ANTHROPIC_API_KEY")
    model=model or os.environ.get("ANTHROPIC_MODEL")
    if not key or not model: raise RuntimeError("Set ANTHROPIC_API_KEY and ANTHROPIC_MODEL for optional Claude use.")
    evidence=[{"id":str(i),"text":line} for i,line in enumerate(report["summary"],1)]
    prompt="Select and order the most relevant evidence IDs for a DTC founder. Return ONLY JSON: {\"ordered_ids\":[\"1\",\"2\",\"3\"]}. Do not change amounts, create actions, or output private reasoning. Evidence: "+json.dumps(evidence)
    body={"model":model,"max_tokens":120,"messages":[{"role":"user","content":prompt}]}
    req=urllib.request.Request("https://api.anthropic.com/v1/messages",json.dumps(body).encode(),{"x-api-key":key,"anthropic-version":"2023-06-01","Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(req,timeout=25) as r: result=json.load(r)
        response=json.loads("".join(x.get("text","") for x in result["content"] if x.get("type")=="text"))
        order=response["ordered_ids"]
        if not isinstance(order,list) or not all(isinstance(x,str) for x in order) or sorted(order)!=[e["id"] for e in evidence]:
            raise ValueError("Evidence ID validation failed")
        byid={e["id"]:e["text"] for e in evidence}
        return {"mode":"Claude-selected, deterministic evidence","summary":[byid[x] for x in order]}
    except Exception:
        return {"mode":"Deterministic fallback (model request/validation failed)","summary":report["summary"]}

def read_sheet_dataset(sheet_id, token=None):
    """Expected tabs: Bank (opening_cash), AP, Events. See README and sample CSVs."""
    from .engine import Invoice,Event,START,cents
    from datetime import date
    def records(tab):
        vals=fetch_sheet_values(sheet_id,tab,token)
        if not vals or len(vals)<2: raise ValueError("Empty sheet tab: "+tab)
        head=vals[0]
        return [dict(zip(head,row)) for row in vals[1:] if row and any(row)]
    def day(stamp): return (date.fromisoformat(stamp)-START).days
    bank=records("Bank")[0]
    opening=cents(bank["opening_cash"])
    if opening<0: raise ValueError("Opening cash must be >= 0")
    inv=[];events=[]
    for r in records("AP"):
        i=Invoice(r["id"],r["vendor"],r["ref"],cents(r["amount"]),day(r["issued"]),day(r["due"]),r["category"],float(r.get("discount_pct") or 0),day(r["discount_date"]) if r.get("discount_date") else 0)
        if not i.id or not i.vendor or not i.ref or i.amount<=0 or i.due<i.issued or not 0<=i.discount_pct<=100: raise ValueError("Invalid AP record "+i.id)
        inv.append(i)
    for r in records("Events"):
        e=Event(r["id"],day(r["date"]),r["kind"],cents(r["amount"]),r["label"])
        if e.kind not in {"shopify","ar","opex"} or e.amount<0: raise ValueError("Invalid event "+e.id)
        events.append(e)
    if len({i.id for i in inv})!=len(inv) or len({e.id for e in events})!=len(events): raise ValueError("Record IDs must be unique")
    return opening,inv,events
