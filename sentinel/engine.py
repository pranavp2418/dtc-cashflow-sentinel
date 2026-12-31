"""Deterministic DTC liquidity engine. Amounts are represented in cents internally.
All inputs are fictional, no transfers or financial-product execution."""
from __future__ import annotations
from dataclasses import dataclass, asdict, replace
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable
import math

START = date(2027, 1, 4)
DAYS = 91
CENT = Decimal("0.01")
def cents(x): return int((Decimal(str(x))*100).quantize(Decimal("1"),rounding=ROUND_HALF_UP))
def dollars(x): return float(Decimal(x)/100)
def iso(day): return (START + timedelta(days=day)).isoformat()
def money(x): return f"${dollars(x):,.0f}"

@dataclass(frozen=True)
class Invoice:
    id: str
    vendor: str
    ref: str
    amount: int
    issued: int
    due: int
    category: str
    discount_pct: float = 0
    discount_day: int = 0

@dataclass(frozen=True)
class Event:
    id: str
    day: int
    kind: str
    amount: int
    label: str

SCENARIOS = {
    "base": {"name":"Base case","description":"Normal sales, Net-30 terms and standard settlement rhythm.","cash":165000,"sales":1,"lag":0,"inventory":1,"ads":1},
    "inventory": {"name":"Inventory crunch","description":"Supplier deposits increase 55% while payouts are delayed by 3 days.","cash":165000,"sales":1,"lag":3,"inventory":1.55,"ads":1},
    "sales": {"name":"Sales slowdown","description":"Net Shopify sales receipts fall 30% and settlements slip two days.","cash":165000,"sales":.70,"lag":2,"inventory":1,"ads":1},
    "ads": {"name":"Ad-spend spike","description":"Meta spend increases 75% for weeks 2–5; receipts remain unchanged.","cash":165000,"sales":1,"lag":0,"inventory":1,"ads":1.75},
}
def dataset(scenario: str):
    if scenario not in SCENARIOS: raise ValueError("Unknown scenario")
    s=SCENARIOS[scenario]
    invoices=[
      Invoice("AP-1001","Northline Textiles","NT-883",cents(34000*s["inventory"]),-18,12,"Inventory",2,3),
      Invoice("AP-1002","Ocean Freight Co.","OF-281",cents(6800),-22,8,"Freight"),
      Invoice("AP-1003","Northline Textiles","NT-912",cents(52000*s["inventory"]),-7,23,"Inventory",1.5,11),
      Invoice("AP-1004","Boxcraft Studio","BC-111",cents(9200),-12,18,"Packaging"),
      Invoice("AP-1005","Northline Textiles","NT-1012",cents(38000*s["inventory"]),14,44,"Inventory",2,30),
      Invoice("AP-1006","Studio Fulfillment","SF-109",cents(12400),-3,27,"Fulfillment"),
      Invoice("AP-1007","Northline Textiles","NT-1201",cents(28000*s["inventory"]),33,63,"Inventory"),
      Invoice("AP-1008","Northline Textiles","NT-1252",cents(21000*s["inventory"]),47,77,"Inventory"),
      Invoice("AP-1009","Kite Creative","KC-217",cents(5500),-35,-5,"Services"),
      Invoice("AP-1010","Ocean Freight Co.","OF-281",cents(6800),-22,8,"Freight"),
      Invoice("AP-1011","Studio Fulfillment","SF-180",cents(10800),27,57,"Fulfillment"),
      Invoice("AP-1012","Boxcraft Studio","BC-163",cents(8500),30,60,"Packaging"),
      Invoice("AP-1013","Kite Creative","KC-245",cents(3600),45,75,"Services"),
    ]
    events=[]
    weekly=[33800,39000,42800,36500,47500,38600,41200,45000,39100,48000,43500,46200,41800]
    for w,total in enumerate(weekly):
        for idx,(day,weight) in enumerate([(1,.40),(3,.35),(5,.25)]):
            events.append(Event(f"SP-{w+1:02}-{idx+1}",w*7+day+s["lag"],"shopify",cents(total*weight*s["sales"]),"Net Shopify settlement"))
        for idx,(day,label,amount) in enumerate([(0,"Subscriptions & rent allocation",4700),(2,"Meta advertising",9000*(s["ads"] if 1<=w<=4 else 1))]):
            events.append(Event(f"OP-{w+1:02}-{idx}",w*7+day,"opex",cents(amount),label))
    for day in range(4,DAYS,14): events.append(Event(f"PAY-{day:02}",day,"opex",cents(18000),"Payroll"))
    for i,(day,amount) in enumerate([(9,9500),(31,12000),(66,8500)]):
        events.append(Event(f"AR-{i+1}",day+s["lag"],"ar",cents(amount*s["sales"]),"Wholesale customer receipt"))
    # Safety floor = fixed two-week cash operating expense run-rate. Actual next 14 days
    # are also considered, so a known operating expense spike increases reserve.
    return cents(s["cash"]),invoices,events

def dedupe(invoices):
    seen={}; valid=[]; duplicates=[]; conflicts=[]
    for i in invoices:
        key=(i.vendor.casefold().strip(),i.ref.casefold().strip())
        if key in seen:
            prior=seen[key]
            duplicates.append((i,prior))
            if i.amount!=prior.amount: conflicts.append((i,prior))
        else:
            seen[key]=i; valid.append(i)
    return valid,duplicates,conflicts

def forecast(opening,events,payments):
    rows=[]
    for day in range(DAYS):
        ev=[e for e in events if e.day==day]
        shop=sum(e.amount for e in ev if e.kind=="shopify")
        ar=sum(e.amount for e in ev if e.kind=="ar")
        ops=sum(e.amount for e in ev if e.kind=="opex")
        ap=sum(a for d,a in payments.values() if d==day)
        floor=max(cents(45400),sum(e.amount for e in events if e.kind=="opex" and day<e.day<=day+14))
        close=opening+shop+ar-ops-ap
        rows.append({"day":day,"date":iso(day),"opening":opening,"shopify":shop,"ar":ar,"opex":ops,"ap":ap,"closing":close,"floor":floor,"headroom":close-floor})
        opening=close
    return rows

def plan(scenario="base",apy=4.25,buffer=5000,*,custom=None):
    if not (0<=apy<=20): raise ValueError("APY must be in 0..20 percent")
    if not (0<=buffer<=100000): raise ValueError("Contingency buffer outside bounds")
    opening,invoices,events=custom if custom else dataset(scenario)
    valid,duplicates,conflicts=dedupe(invoices)
    conflict_ids={a.id for a,b in conflicts}|{b.id for a,b in conflicts}
    # Keep the original obligation in the forecast even for a duplicate conflict.
    payments={i.id:(max(i.due,0),i.amount) for i in valid if i.due<DAYS}
    initial=forecast(opening,events,payments)
    audit=[]; discounts={}; reasons={}
    for i in sorted(valid,key=lambda x:x.discount_day):
        if i.id not in payments or i.id in conflict_ids or not i.discount_pct or i.discount_day>=i.due or i.discount_day<max(i.issued,0):
            continue
        saving=round(i.amount*i.discount_pct/100)
        net=i.amount-saving
        foregone=round(net*((1+apy/100)**((i.due-i.discount_day)/365)-1))
        candidate=dict(payments);candidate[i.id]=(i.discount_day,net)
        projected=forecast(opening,events,candidate)
        allowed=saving>foregone and min(x["headroom"] for x in projected)>=cents(buffer)
        reasons[i.id]=f"Discount {money(saving)} vs approx. {money(foregone)} foregone yield; minimum projected cushion {money(min(x['headroom'] for x in projected))}."
        if allowed:
            payments=candidate;discounts[i.id]=saving
    daily=forecast(opening,events,payments)
    min_row=min(daily,key=lambda x:x["headroom"])
    # No optimistic liquidity access. A sweep may remain committed for every day in the
    # forecast, and must leave the 14-day floor + discretionary contingency untouched.
    available=max(0,min(opening-daily[0]["floor"],min_row["headroom"])-cents(buffer))
    sweep=(available//cents(1000))*cents(1000)
    yield30=round(sweep*((1+apy/100)**(30/365)-1))
    yield91=round(sweep*((1+apy/100)**(DAYS/365)-1))
    invoices_out=[]
    for i in valid:
        if i.id not in payments: continue
        day,paid=payments[i.id]; row=daily[day]
        if i.id in conflict_ids:
            action="REVIEW";reason="Conflicting duplicate amounts; retain obligation in cash forecast, escalate before payment."
        elif row["headroom"]<0:
            action="REVIEW";reason=f"Due-day cash {money(row['closing'])} is below operating floor {money(row['floor'])}. Review supplier terms; do not silently defer this liability."
        elif i.due<0:
            action="REVIEW";reason="Invoice is already overdue. Confirm liability and agree a payment date with the supplier."
        elif i.id in discounts:
            action="EARLY DISCOUNT";reason=reasons[i.id]+" Guardrail passed; human approval required."
        else:
            action="PAY ON DUE";reason=reasons.get(i.id,"No economically justified early discount; preserve working capital until the contractual due date.")
        invoices_out.append({**asdict(i),"amount":dollars(i.amount),"issuedDate":iso(i.issued),"dueDate":iso(i.due),"paymentDate":iso(day),"plannedAmount":dollars(paid),"discountSaving":dollars(discounts.get(i.id,0)),"action":action,"reason":reason,"headroom":dollars(row["headroom"])})
    for i,orig in duplicates:
        invoices_out.append({**asdict(i),"amount":dollars(i.amount),"dueDate":iso(i.due),"issuedDate":iso(i.issued),"paymentDate":None,"plannedAmount":0,"discountSaving":0,"action":"QUARANTINE","reason":f"Vendor + invoice reference matches {orig.id}; excluded from cash outflow pending human review.","headroom":None})
    invoices_out.sort(key=lambda x: ({"QUARANTINE":0,"REVIEW":1,"EARLY DISCOUNT":2,"PAY ON DUE":3}[x["action"]],x["due"]))
    weekly=[]
    for w in range(13):
        rows=daily[w*7:(w+1)*7]
        weekly.append({"week":w+1,"start":rows[0]["date"],"end":rows[-1]["date"],"opening":dollars(rows[0]["opening"]),"shopify":dollars(sum(x["shopify"] for x in rows)),"ar":dollars(sum(x["ar"] for x in rows)),"opex":dollars(sum(x["opex"] for x in rows)),"ap":dollars(sum(x["ap"] for x in rows)),"closing":dollars(rows[-1]["closing"]),"minCash":dollars(min(x["closing"] for x in rows)),"floor":dollars(max(x["floor"] for x in rows)),"minHeadroom":dollars(min(x["headroom"] for x in rows)),"checkingAfterSweep":dollars(rows[-1]["closing"]-sweep)})
    bank={"id":"BANK-001","account":"Operating checking","openingCash":dollars(opening),"annualYield":0,"date":iso(0)}
    booked_ap=sum(i.amount for i in valid if i.issued<=0)
    future_ap=sum(i.amount for i in valid if i.issued>0)
    dup=sum(i.amount for i,_ in duplicates)
    issue_ages={"overdue":0,"due_0_14":0,"due_15_30":0,"due_31_plus":0}
    for i in valid:
        if i.issued>0: continue
        issue_ages["overdue" if i.due<0 else "due_0_14" if i.due<=14 else "due_15_30" if i.due<=30 else "due_31_plus"]+=i.amount
    issues=[x for x in invoices_out if x["action"] in ("REVIEW","QUARANTINE")]
    shortage=max(0,-min_row["headroom"])
    audits=[
      {"stage":"Ingest","result":"PASS","evidence":f"Bank opening {money(opening)}; {len(invoices)} invoices; {len(events)} scheduled settlement / expense events."},
      {"stage":"AP triage","result":"REVIEW" if duplicates else "PASS","evidence":f"{len(duplicates)} duplicate(s) quarantined; {money(dup)} excluded; primary liabilities retained."},
      {"stage":"Liquidity forecast","result":"REVIEW" if shortage else "PASS","evidence":f"Lowest daily cushion {money(min_row['headroom'])} on {min_row['date']} (Week {min_row['day']//7+1})."},
      {"stage":"Discount optimizer","result":"PASS","evidence":f"{len(discounts)} discounts selected; estimated savings {money(sum(discounts.values()))}; no early payment without a positive net benefit and safe reserve."},
      {"stage":"Treasury optimizer","result":"PASS","evidence":(f"Sweep blocked: forecast already falls {money(shortage)} below the operating floor; no treasury allocation can worsen the breach." if shortage else f"No sweep: headroom does not support an additional $1,000 allocation under the reserve and contingency policy." if not sweep else f"Proposed {money(sweep)} sweep; 14-day operating floor and {money(cents(buffer))} contingency preserved over entire model horizon.")},
      {"stage":"Human review","result":"PENDING","evidence":f"{len(issues)} anomalies/at-risk obligations; recommendations are non-executable simulations."},
    ]
    summary=[]
    if shortage: summary.append(f"Cash is projected to fall {money(shortage)} below the required operating floor on {min_row['date']}. Keep excess funds in checking and review supplier commitments and settlement timing.")
    else: summary.append(f"Cash remains above the modeled 14-day operating reserve. The narrowest cushion is {money(min_row['headroom'])} on {min_row['date']}.")
    summary.append(f"Quarantine {len(duplicates)} suspected duplicate invoice(s) totaling {money(dup)}. Confirm obligations with vendors; do not automatically pay duplicate records.")
    summary.append(f"Propose a {money(sweep)} sweep into a hypothetical {apy:g}% APY liquid treasury bucket, with estimated 30-day yield of {money(yield30)}. Human approval is required; no real transfers.")
    return {"scenario":scenario,"scenarioName":SCENARIOS[scenario]["name"],"description":SCENARIOS[scenario]["description"],"source":"Synthetic data · deterministic policy engine",
      "bank":bank,"metrics":{"openingCash":dollars(opening),"endingCash":dollars(daily[-1]["closing"]),"minimumCash":dollars(min(x["closing"] for x in daily)),"minHeadroom":dollars(min_row["headroom"]),"minDate":min_row["date"],"minWeek":min_row["day"]//7+1,"shortfall":dollars(shortage),"reserve":dollars(daily[0]["floor"]),"bookedAP":dollars(booked_ap),"futureAP":dollars(future_ap),"ar":dollars(sum(e.amount for e in events if e.kind=="ar")),"shopify":dollars(sum(e.amount for e in events if e.kind=="shopify" and e.day<DAYS)),"duplicateAmount":dollars(dup),"discountSavings":dollars(sum(discounts.values())),"sweep":dollars(sweep),"yield30":dollars(yield30),"yield91":dollars(yield91),"apy":apy,"contingency":buffer,"days":DAYS,"reviewCount":len(issues)},
      "weekly":weekly,"daily":[{k:(dollars(v) if k not in ("day","date") else v) for k,v in row.items()} for row in daily],"invoices":invoices_out,"events":[{**asdict(e),"amount":dollars(e.amount),"date":iso(e.day)} for e in events],"aging":{k:dollars(v) for k,v in issue_ages.items()},"audit":audits,"summary":summary,
      "assumptions":{"horizon":"91 calendar days starting 2027-01-04; all events dated, cash not accrual revenue.","reserve":"Greater of $45,400 recurring 14-day operating cash run rate or known following 14 days' operating expenses. Extra discretionary contingency for sweeps/early discounts.","sweep":"Single simulated allocation sized by minimum headroom across 91 days; no reliance on withdrawals or future interest; APY illustrative, not an actual quote.","discount":"Early pay only when discount exceeds foregone modeled yield and all 91 days preserve reserve + contingency. No discount means wait until contractual due date, subject to overdue/escalation rules.","duplicate":"Exact normalized vendor + invoice reference. First record remains in forecast; subsequent records excluded, differing amounts escalate both.","workingCapital":"Illustrative DIO 62 days + DSO 5 days − DPO 30 days = 37-day cash conversion cycle; assumptions, not measured historical ratios."}}

def run_evals():
    cases=[]
    def check(name,fn):
        try: ok=bool(fn()); detail="Expected invariant satisfied" if ok else "Invariant failed"
        except Exception as e: ok=False;detail=str(e)
        cases.append({"name":name,"pass":ok,"detail":detail})
    b=plan();i=plan("inventory");s=plan("sales");a=plan("ads")
    check("13 weekly periods / 91 daily periods",lambda:len(b["weekly"])==13 and len(b["daily"])==91)
    check("Daily cash identity balances to the cent",lambda:all(abs(r["opening"]+r["shopify"]+r["ar"]-r["opex"]-r["ap"]-r["closing"])<.011 for r in b["daily"]))
    check("Closing cash carries into following day",lambda:all(x["closing"]==y["opening"] for x,y in zip(b["daily"],b["daily"][1:])))
    check("Duplicate vendor reference is quarantined",lambda:sum(x["action"]=="QUARANTINE" for x in b["invoices"])==1)
    check("Duplicate $6,800 not scheduled twice",lambda:b["metrics"]["duplicateAmount"]==6800 and next(x for x in b["invoices"] if x["id"]=="AP-1010")["plannedAmount"]==0)
    check("Overdue invoice requires human review",lambda:next(x for x in b["invoices"] if x["id"]=="AP-1009")["action"]=="REVIEW")
    check("No-discount AP never pays early",lambda:all(not x["paymentDate"] or x["discount_pct"] or x["paymentDate"]>=x["dueDate"] for x in b["invoices"]))
    check("Inventory shock actually raises scheduled inventory obligations",lambda:sum(x["amount"] for x in i["invoices"] if x["category"]=="Inventory")>sum(x["amount"] for x in b["invoices"] if x["category"]=="Inventory"))
    check("Sales slowdown reduces receipts",lambda:s["metrics"]["shopify"]<b["metrics"]["shopify"])
    check("Advertising spike raises operating burn",lambda:sum(x["opex"] for x in a["weekly"])>sum(x["opex"] for x in b["weekly"]))
    check("Sweep maintains 14-day reserve + contingency",lambda:all(x["metrics"]["sweep"]==0 or all(y["headroom"]-x["metrics"]["sweep"]>=x["metrics"]["contingency"]-0.01 for y in x["daily"]) for x in [b,i,s,a]))
    check("Liquidity breach blocks treasury sweep",lambda:all(x["metrics"]["shortfall"]==0 or x["metrics"]["sweep"]==0 for x in [b,i,s,a]))
    check("Zero APY returns zero modeled interest",lambda:plan(apy=0)["metrics"]["yield30"]==0)
    check("Higher contingency cannot increase sweep",lambda:plan(buffer=15000)["metrics"]["sweep"]<=b["metrics"]["sweep"])
    check("Weekly rollup agrees with daily closing cash",lambda:b["weekly"][-1]["closing"]==b["daily"][-1]["closing"])
    check("All decisions are in a bounded action vocabulary",lambda:all(x["action"] in {"PAY ON DUE","QUARANTINE","REVIEW","EARLY DISCOUNT"} for x in b["invoices"]))
    opening,invs,ev=dataset("base")
    conflict=replace(invs[-1],id="AP-X",vendor=invs[0].vendor,ref=invs[0].ref,amount=invs[0].amount+20000)
    check("Conflicting duplicate escalates primary record",lambda: next(x for x in plan(custom=(opening,[*invs,conflict],ev))["invoices"] if x["id"]==invs[0].id)["action"]=="REVIEW")
    check("Early discounts save money without reducing liquidity below policy",lambda:all(x["metrics"]["discountSavings"]==0 or min(y["headroom"] for y in x["daily"])>=x["metrics"]["contingency"] for x in [b,i,s,a]))
    return {"passed":sum(c["pass"] for c in cases),"total":len(cases),"cases":cases}
