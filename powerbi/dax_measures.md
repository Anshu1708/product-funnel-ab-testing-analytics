# Power BI Data Model & DAX Measures — Project 3 (Product Growth Funnel & A/B Testing)

## 1. Star Schema Relationships
Import both clean CSV files from `data_clean/` into Power BI Desktop:
- `dim_users[user_id]` (1) → `fact_funnel_sessions[user_id]` (*)
- Create a Calendar table linked to `fact_funnel_sessions[session_date]`.

## 2. Core DAX Measures

```dax
Valid Sessions =
COUNTROWS(fact_funnel_sessions)

Activation Rate % =
DIVIDE(SUM(fact_funnel_sessions[step_activated]), [Valid Sessions], 0)

Paid Conversion Rate % =
DIVIDE(SUM(fact_funnel_sessions[step_converted_paid]), [Valid Sessions], 0)

D7 Retention Rate % =
DIVIDE(SUM(fact_funnel_sessions[retained_d7]), [Valid Sessions], 0)

ARPU (INR) =
DIVIDE(SUM(fact_funnel_sessions[revenue_inr]), [Valid Sessions], 0)

Channel ROAS =
DIVIDE(
    SUM(fact_funnel_sessions[revenue_inr]),
    SUM(dim_users[acquisition_cost_inr]),
    0
)

Control Paid Conversion % =
CALCULATE([Paid Conversion Rate %], fact_funnel_sessions[variant] = "control")

Treatment Paid Conversion % =
CALCULATE([Paid Conversion Rate %], fact_funnel_sessions[variant] = "treatment")

Conversion Lift (pp) =
([Treatment Paid Conversion %] - [Control Paid Conversion %]) * 100

Relative Conversion Lift % =
DIVIDE(
    [Treatment Paid Conversion %] - [Control Paid Conversion %],
    [Control Paid Conversion %],
    0
)
```

## 3. Recommended Report Pages (Power BI Desktop)
1. **Page 1 — A/B Experiment Scorecard:** KPI cards (`Control Paid Conversion %`, `Treatment Paid Conversion %`, `Conversion Lift (pp)`, `Relative Conversion Lift %`), weekly trend line comparing variants, device slicer (`Mobile`, `Desktop`).
2. **Page 2 — Multi-Step Funnel Drop-Off:** Funnel visual across `Landing` → `Signup Started` → `Activated` → `Engaged` → `Paid Converted` split by `variant` and `device_type`.
3. **Page 3 — Channel ROI & D7 Retention:** Scatter/bar visual of `Channel ROAS`, `Paid Conversion Rate %`, and `D7 Retention Rate %` across `Organic`, `YouTube`, `Search Ads`, and `Instagram`.
