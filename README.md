# Project 3: Product Growth Funnel & A/B Experimentation Analytics

**Stack:** Python (`Pandas`, `NumPy`, `SciPy`, `Matplotlib`, `Seaborn`) | SQL (SQLite, CTEs, Funnel & Attribution Queries) | Power BI (Star Schema & DAX)

---

## 1. What This Project Is About
A **product analytics and statistical A/B testing pipeline** evaluating a streamlined 2-step onboarding redesign (**Treatment**) against a legacy 5-step flow (**Control**) across **41,980 raw web/mobile session logs**. It sanitizes telemetry noise, verifies experiment randomization integrity (Sample Ratio Mismatch), runs hypothesis tests in `SciPy`, breaks down device/channel performance in SQL, and delivers a roll-out and ad-spend reallocation recommendation.

---

## 2. Problems in This Situation
Product and growth teams frequently ship UI changes or scale ad channels off raw tracking logs without rigorous statistical validation:
1. **Dirty Telemetry & Experiment Contamination:** Raw logs contained `1,450` automated bot sessions (`dwell_seconds < 4` or bot flag), `850` duplicate session pings, and `180` cross-variant contaminated users (`360` sessions exposed to both Control and Treatment).
2. **Unverified Randomization Split:** Teams risk trusting biased A/B results if traffic allocation deviates from the expected 50/50 split (Sample Ratio Mismatch).
3. **Unknown Segment Friction & Ad ROAS Leakage:** Product leaders didn't know whether onboarding friction hurt Mobile vs Desktop differently, or which acquisition channels (`Organic`, `YouTube`, `Search Ads`, `Instagram`) were losing money on CAC.

---

## 3. Solution Implemented in That Situation
Built a rigorous telemetry-cleaning, statistical testing, and SQL funnel attribution solution:
- **Telemetry Sanitization (`41,980` → `39,320` valid sessions):** Stripped `1,450` bot sessions, `850` duplicate pings, and `360` contaminated sessions (`19,636` Control vs `19,684` Treatment).
- **Randomization Verified (SRM Passed):** Chi-Square test confirmed balanced traffic (`chi2 = 0.0586`, `p = 0.8087`).
- **Statistically Significant Rollout Proof (`p < 0.001`):** Treatment lifted paid conversion from **5.09%** to **7.66%** (**+2.57 pp** absolute / **+50.6%** relative lift, 95% CI `[2.09, 3.06]` pp, `z = 10.443`), raised account activation by **+8.68 pp** (**29.29%** → **37.98%**), and boosted Day-7 retention by **+2.38 pp** (**8.17%** → **10.55%**, `p = 6.66e-16`).
- **Mobile-First & ROAS Recommendations:** Proved Mobile activation surged **+11.09 pp** (**24.46%** → **35.55%**) vs **+2.41 pp** on Desktop while cutting activation time from **~115s** to **~52s**; flagged **Instagram** (**3.61%** conv, **0.29x ROAS**) and **Search Ads** (**0.48x ROAS**) for budget reallocation toward **YouTube** (**1.32x ROAS**) and **Organic** (**7.88%** conv).

---

## 4. Step-by-Step Path Taken to Solve It
1. **Telemetry Filtering (`scripts/run_pipeline.py`):** Deduplicated on `session_id`, removed bot traffic (`is_bot_traffic == 1` or `dwell_seconds < 4`), and excluded any `user_id` assigned to `> 1` experiment variant before testing.
2. **SRM Chi-Square Validation (`SciPy`):** Tested observed Control vs Treatment session counts (`19,636` vs `19,684`) against a 50/50 split (`stats.chisquare`) to confirm experiment validity.
3. **Two-Proportion Z-Tests & Confidence Intervals:** Implemented pooled two-proportion z-tests and unpooled 95% Wald confidence intervals across Paid Conversion, Activation Rate, and Day-7 Retention.
4. **SQL Funnel & Channel Attribution (`sql/funnel_ab_queries.sql`):** Loaded `dim_users.csv` and `fact_funnel_sessions.csv` into SQLite and queried multi-step funnel drop-offs, Mobile vs Desktop lift splits, and channel-level CAC vs Revenue ROAS.
5. **Visual & Power BI Dashboard (`powerbi/Product_Funnel_AB_Testing.pbip`, `powerbi/dax_measures.md` & `outputs/dashboard_preview.png`):** Built a 4-page custom-themed (**Indigo & Growth Mint**) Power BI Project (`.pbip` + TMDL + PBIR) with a Star Schema semantic model, weekly Calendar table, 21 DAX measures, and 4 interactive pages (**A/B Scorecard**, **Funnel Drop-Off**, **Channel ROAS**, **Device & Weekly**).

---

## 5. Dashboard Preview & How to Run
![Dashboard Preview](outputs/dashboard_preview.png)

```bash
python scripts/run_pipeline.py
```
Open [Product_Funnel_AB_Testing.pbip](powerbi/Product_Funnel_AB_Testing.pbip) directly in **Power BI Desktop** (if cloned to a different path, update the `DataFolderPath` Power Query parameter under **Transform data → Edit parameters** to point to `data_clean/`, then save as `.pbix` if desired). See [powerbi/dax_measures.md](powerbi/dax_measures.md) for the DAX reference.
