# DTC CashFlow Sentinel
**Agentic AP Triage & Treasury Yield Optimizer** — a finance-first portfolio workflow prototype for a fictional direct-to-consumer apparel brand. Built with Python, a browser dashboard, a guarded optional Claude evidence-presentation adapter and a read-only Google Sheets API adapter.

## Demo & scope
The public dashboard is a **synthetic, recommendation-only scenario model**. It does not connect to banks, initiate payouts, hold actual funds, or offer a financial product. All investment yields are hypothetical. The default mode is a deterministic Python agent workflow, not a connected production LLM. Optional Claude and Google Sheets API adapters require user-configured credentials and run locally; the public app does not expose credentials.

## Business problem
Inventory supplier payments, operating expenses, payroll, and delayed Shopify settlements can drive a cash shortfall even if the brand generates sales. Model actual cash movement rather than confusing cash receipts with recognized P&L revenue. Use a contract-aware AP schedule and 14-day liquidity floor before approving any hypothetical treasury allocation.

### Four reproducible scenarios
| Scenario | Minimum headroom vs. operating floor | Hypothetical sweep | Discount savings |
|---|---:|---:|---:|
| Base case | $40,020 | $35,000 | $2,220 |
| Inventory crunch | -$11,975 | $0 | $0 |
| Sales slowdown | -$43,100 | $0 | $0 |
| Ad-spend spike | $13,020 | $8,000 | $2,220 |

Base case at 4.25% illustrative APY: $119.94 estimated 30-day yield on $35,000. Duplicate vendor invoice: $6,800 excluded, while primary liability remains in the forecast. These are simulated model outputs, not measured client ROI.

## Financial method
- **91-day direct cash flow**: daily opening bank cash + net Shopify settlements + wholesale collections − operating expenses − AP scheduled at contractual due dates = closing cash. Roll up into 13 weekly periods, retaining lowest daily headroom.
- **AP aging**: issued invoices are separated from future purchase commitments. Exact normalized vendor/reference duplicate key; duplicate records are excluded, amount conflicts escalate both records while retaining a primary liability.
- **Liquidity**: reserve is the greater of $45,400 recurring 14-day operating cash requirement and known next 14 days' operating expense events. The forecast never silently removes an obligation due to insufficient cash.
- **Discount**: pay early only when savings exceed modeled foregone yield and the entire 91-day horizon retains reserve + extra contingency. No discount means pay on the contractual due date, unless escalation is required.
- **Yield**: sweep only a conservative amount of the minimum daily surplus, rounded down to $1,000 and less an extra contingency. The model never depends on future interest or treasury redemption to keep checking above the reserve. Interest = principal × ((1 + annual yield)^(days/365) − 1).
- **Human review**: inspect evidence and record session-only review acknowledgment or escalation. No execution endpoint.
- **Agent boundary**: ingest → dedupe → daily forecast → deterministic policy → validation → founder-facing executive summary. Optional Claude can reorder verified evidence identifiers only; strict validation/fallback prevents the model editing financial facts.

## Run locally
Python 3.10+, no third-party dependencies.
```bash
python -m unittest discover -s tests -v
python generate.py
python dev.py
```
Open http://127.0.0.1:8000. The dashboard queries the same Python engine through /api/forecast and has clearly labeled precomputed fallback snapshots.

## Google Sheets / Excel
Download a formula-based weekly forecast from the dashboard. Under `sample-data/`, import the Bank, AP and Events CSVs into three named Sheets tabs. The 13-week-forecast CSV includes linked opening/closing formulas compatible with Sheets/Excel.
For an optional actual API-connected run, use an authorized OAuth access token restricted to spreadsheets.readonly in the environment (never paste a token into the repository or browser):
```bash
python cli.py --sheet-id YOUR_SHEET_ID --output report.json
```
The adapter validates the schema, record identities, event types and dates. The synthetic scenario mode requires no token. For optional Claude evidence presentation, configure ANTHROPIC_API_KEY and ANTHROPIC_MODEL locally and add `--claude`:
```bash
python cli.py --scenario inventory --claude --output report.json
```
Claude is optional and not required for deterministic controls. Neither external credentialed service has been exercised by the default public demo.

## Tests
18 executable financial invariants across four scenarios, plus invalid-input tests. Checks cover duplicate invoices, conflicting duplicates, no-discount early payment, due dates, 91-day cash identity, carry-forward, weekly roll-up, no sweep during liquidity breach, minimum reserve and contingency, APY and sales/ad shocks. Run the above test command or inspect the evaluation dashboard.

## Loom walkthrough (2–4 minutes)
1. Explain the DTC cash conversion problem and show the 13-week forecast.
2. Open AP triage; inspect the $6,800 duplicate and the early-discount decision evidence.
3. Show base-case $35,000 sweep and hypothetical yield. Switch to Inventory crunch; demonstrate reserve breach and automatic sweep block.
4. Open Evaluation and show 18 policy tests. Export formula CSV, clarify synthetic data and human review. Avoid representing a simulated result as a real customer outcome.

## Limitations
Daily cash movements rather than intraday ordering, no transactional banking, no actual yields, no tax/FX/credit exposure modeling, no persistent user approvals, scenario data rather than customer records, fixed 91-day model horizon, no treasury redemption or execution. Production adoption would require authorized feeds, verified settlement timing, access controls, idempotent execution, immutable audit logs, and independent finance/compliance review.
