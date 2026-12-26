# NorthStar Data Pipeline Reliability Platform

## Setup

```bash
pip install -r requirements.txt
python -m src.generate_data
python -m src.pipeline
python -m pytest -q
streamlit run app.py
```

AI is optional. Set `AI_API_KEY` and `AI_MODEL` to enable it.
Set `AI_DISABLED=1` to force fallback mode.

## Architecture

```mermaid
flowchart LR
  CSV[Raw CSV and JSON] --> R[Rules engine] --> AI[AI diagnosis or fallback]
  R --> P[Recovery planner] --> H{Human approval} --> S[Staging rec_ tables] --> V[Verification] --> A[Audit log]
  R --> UI[Streamlit console]
```

## Score formula

Severity weight (40, 30, 20, 10) + 30 x min(records/500, 1)
+ 20 x min(amount/500000, 1) + pipeline criticality (0 to 10)

## Advanced requirements

- A1: idempotent loading
- A5: approval gate and audit trail
- A8: recovery scorecard

## Known limitations

Synthetic data, local SQLite only, one batch of 500 orders, rules tied to
the demo runs, delivery delay is listed as a metric at risk but not calculated,
and approver identity is not authenticated.

## Screenshots

- [Ranked incidents](screenshots/01-ranked-incidents.png)
- [Recovery plan](screenshots/02-recovery-plan.png)
- [AI fallback diagnosis](screenshots/03-ai-fallback-diagnosis.png)
- [Audit trail](screenshots/04-audit-trail.png)
