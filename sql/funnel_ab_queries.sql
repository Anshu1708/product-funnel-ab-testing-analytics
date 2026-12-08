-- ============================================================================
-- Project 3: Product Growth Funnel & A/B Experimentation Analytics
-- Compatible with SQLite 3.35+ / PostgreSQL / MySQL 8+
-- ============================================================================

-- Query 1: Overall Funnel Step Conversion & Drop-Off Analysis
SELECT
    COUNT(*) AS total_valid_sessions,
    SUM(step_signup_started) AS step_2_signup_started,
    SUM(step_activated) AS step_3_activated,
    SUM(step_engaged) AS step_4_engaged,
    SUM(step_converted_paid) AS step_5_converted_paid,
    ROUND(100.0 * SUM(step_signup_started) / COUNT(*), 2) AS pct_landing_to_signup,
    ROUND(100.0 * SUM(step_activated) / NULLIF(SUM(step_signup_started), 0), 2) AS pct_signup_to_activated,
    ROUND(100.0 * SUM(step_engaged) / NULLIF(SUM(step_activated), 0), 2) AS pct_activated_to_engaged,
    ROUND(100.0 * SUM(step_converted_paid) / NULLIF(SUM(step_engaged), 0), 2) AS pct_engaged_to_paid,
    ROUND(100.0 * SUM(step_converted_paid) / COUNT(*), 2) AS pct_overall_conversion
FROM fact_funnel_sessions;

-- Query 2: A/B Experiment Performance (Control vs Treatment)
SELECT
    variant,
    COUNT(*) AS sessions,
    SUM(step_activated) AS activated_users,
    SUM(step_engaged) AS engaged_users,
    SUM(step_converted_paid) AS paid_conversions,
    SUM(retained_d7) AS d7_retained_users,
    ROUND(100.0 * SUM(step_activated) / COUNT(*), 2) AS activation_rate_pct,
    ROUND(100.0 * SUM(step_converted_paid) / COUNT(*), 2) AS conversion_rate_pct,
    ROUND(100.0 * SUM(retained_d7) / COUNT(*), 2) AS d7_retention_pct,
    ROUND(SUM(revenue_inr), 0) AS total_revenue_inr,
    ROUND(AVG(revenue_inr), 2) AS arpu_inr
FROM fact_funnel_sessions
GROUP BY variant
ORDER BY variant;

-- Query 3: Device-Segmented A/B Lift Check (Preventing Simpson's Paradox)
WITH seg AS (
    SELECT
        device_type,
        variant,
        COUNT(*) AS sessions,
        ROUND(100.0 * SUM(step_activated) / COUNT(*), 2) AS activation_pct,
        ROUND(100.0 * SUM(step_converted_paid) / COUNT(*), 2) AS conversion_pct,
        ROUND(AVG(time_to_activate_sec), 1) AS avg_activation_sec
    FROM fact_funnel_sessions
    GROUP BY device_type, variant
)
SELECT
    c.device_type,
    c.sessions AS control_sessions,
    t.sessions AS treatment_sessions,
    c.activation_pct AS control_activation_pct,
    t.activation_pct AS treatment_activation_pct,
    ROUND(t.activation_pct - c.activation_pct, 2) AS activation_pp_lift,
    c.conversion_pct AS control_conv_pct,
    t.conversion_pct AS treatment_conv_pct,
    ROUND(t.conversion_pct - c.conversion_pct, 2) AS conversion_pp_lift,
    c.avg_activation_sec AS control_sec,
    t.avg_activation_sec AS treatment_sec
FROM seg c
JOIN seg t ON c.device_type = t.device_type
WHERE c.variant = 'control' AND t.variant = 'treatment'
ORDER BY c.device_type;

-- Query 4: Acquisition Channel Efficiency (Conversion, Revenue & Spend ROI)
SELECT
    u.channel,
    COUNT(*) AS sessions,
    ROUND(100.0 * SUM(f.step_converted_paid) / COUNT(*), 2) AS conversion_rate_pct,
    ROUND(100.0 * SUM(f.retained_d7) / COUNT(*), 2) AS d7_retention_pct,
    ROUND(SUM(f.revenue_inr), 0) AS total_revenue_inr,
    ROUND(SUM(u.acquisition_cost_inr), 0) AS total_cac_spend_inr,
    ROUND(SUM(f.revenue_inr) / NULLIF(SUM(u.acquisition_cost_inr), 0), 2) AS roas_ratio
FROM fact_funnel_sessions f
JOIN dim_users u ON f.user_id = u.user_id
GROUP BY u.channel
ORDER BY roas_ratio DESC;

-- Query 5: Weekly Conversion & Revenue Trend Across Variants
SELECT
    strftime('%Y-W%W', session_date) AS session_week,
    variant,
    COUNT(*) AS sessions,
    ROUND(100.0 * SUM(step_converted_paid) / COUNT(*), 2) AS conversion_rate_pct,
    ROUND(SUM(revenue_inr), 0) AS weekly_revenue_inr
FROM fact_funnel_sessions
GROUP BY session_week, variant
ORDER BY session_week, variant;
