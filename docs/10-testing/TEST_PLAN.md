# Test plan for launch

Which tests must pass before the shop opens, who runs them, and when they count as passed. The cases are in [test cases](TEST_CASES.md).

| Phase | Where | What | Passed when | Responsible |
| --- | --- | --- | --- | --- |
| 1. Code | CI | All 11 jobs | Green for the commit that goes live | Engineering |
| 2. Staging | Staging with a worker | Purchase, refund, custom print, return; outages; rollback; load | No critical or high defect; speed targets met | Engineering, QA |
| 3. Production, closed | Production with stock at zero except one product | Steps 5 to 7 of [production on Render](../11-devops/PRODUCTION_RENDER.md) | Every box ticked, with evidence | Owner, engineering |
| 4. Live money and parcel | Production | TC-101 to TC-103 | Money and parcel arrive and come back | Owner |
| 5. People | Production | Keyboard and screen reader; accountant; lawyer | Signed with name and date | QA, outside professionals |
| 6. Soft launch | Production, few customers | Daily look at payments, stock, errors, tickets | 4 to 6 weeks without an unexplained difference | Owner |

**Start:** phase 2 needs a worker on staging. Phase 3 needs production.

**Stop:** a critical defect, a difference in money or stock that nobody can explain, or customer data seen by somebody else.

**Data:** made-up customers only. Delhivery refuses made-up contact details, so use your own address for real parcels.

**State on 2026-12-17:** phase 1 ran locally in part (see the [history](TEST_RUN_HISTORY.md)); phases 2 to 6 have not started.
