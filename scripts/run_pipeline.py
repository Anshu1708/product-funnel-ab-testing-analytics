"""Project 3: Product Growth Funnel & A/B Experimentation Analytics Pipeline.

Generates 42,000+ raw session logs across control and treatment onboarding flows,
cleans bot traffic, duplicate tracking pings, and cross-assigned contaminated users,
executes SQL funnel queries, runs statistical hypothesis testing (SRM Chi-Square,
Two-Proportion Z-Test, 95% CI), and exports Power BI-ready tables + executive charts.
"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats


BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data_raw"
CLEAN_DIR = BASE_DIR / "data_clean"
SQL_PATH = BASE_DIR / "sql" / "funnel_ab_queries.sql"
OUT_DIR = BASE_DIR / "outputs"

CHANNELS = {
    "Organic": {"prob": 0.34, "cac": 0.0, "intent": 1.15},
    "YouTube": {"prob": 0.26, "cac": 18.0, "intent": 1.10},
    "Search Ads": {"prob": 0.22, "cac": 38.0, "intent": 1.02},
    "Instagram": {"prob": 0.18, "cac": 42.0, "intent": 0.78},
}


def generate_raw_datasets(seed: int = 42) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    n_users = 39500
    ch_names = list(CHANNELS.keys())
    ch_probs = [CHANNELS[c]["prob"] for c in ch_names]
    user_channels = rng.choice(ch_names, size=n_users, p=ch_probs)
    user_devices = rng.choice(["Mobile", "Desktop"], size=n_users, p=[0.72, 0.28])
    user_variants = rng.choice(["control", "treatment"], size=n_users, p=[0.5, 0.5])

    start_dt = pd.Timestamp("2026-08-01")
    user_rows = []
    sess_rows = []

    for idx in range(1, n_users + 1):
        uid = f"USR{idx:06d}"
        ch = str(user_channels[idx - 1])
        dev = str(user_devices[idx - 1])
        var = str(user_variants[idx - 1])
        cac = round(CHANNELS[ch]["cac"] * rng.uniform(0.85, 1.15), 2) if CHANNELS[ch]["cac"] > 0 else 0.0
        sdate = (start_dt + pd.Timedelta(days=int(rng.integers(0, 70)))).strftime("%Y-%m-%d")

        user_rows.append({
            "user_id": uid,
            "channel": ch,
            "device_type": dev,
            "acquisition_cost_inr": cac,
        })

        intent = CHANNELS[ch]["intent"]
        p_signup = min(0.85, 0.54 * intent * (1.05 if dev == "Desktop" else 0.96))
        s_signup = int(rng.random() < p_signup)

        # Treatment fixes heavy mobile OTP/form friction
        if s_signup:
            base_act = 0.68 if dev == "Desktop" else 0.44
            lift_act = 0.06 if dev == "Desktop" else 0.21
            p_act = min(0.95, (base_act + (lift_act if var == "treatment" else 0.0)) * (0.98 + 0.04 * intent))
            s_act = int(rng.random() < p_act)
        else:
            s_act = 0

        if s_act:
            p_eng = 0.62 if var == "control" else 0.69
            s_eng = int(rng.random() < p_eng)
        else:
            s_eng = 0

        if s_eng:
            p_paid = min(0.55, 0.26 * intent * (1.08 if var == "treatment" else 1.0))
            s_paid = int(rng.random() < p_paid)
        else:
            s_paid = 0

        d7_ret = int(rng.random() < (0.48 if s_paid else (0.21 if s_eng else 0.04)))
        rev = round(float(rng.choice([199, 299, 499, 999], p=[0.40, 0.35, 0.18, 0.07])), 2) if s_paid else 0.0
        act_sec = round(float(max(12.0, rng.normal(115 if var == "control" else 52, 18))), 1) if s_act else np.nan

        sess_rows.append({
            "session_id": f"SES{idx:06d}",
            "user_id": uid,
            "session_date": sdate,
            "variant": var,
            "device_type": dev,
            "is_bot_traffic": 0,
            "dwell_seconds": int(rng.integers(25, 480)),
            "step_signup_started": s_signup,
            "step_activated": s_act,
            "step_engaged": s_eng,
            "step_converted_paid": s_paid,
            "retained_d7": d7_ret,
            "time_to_activate_sec": act_sec,
            "revenue_inr": rev,
        })

    df_users = pd.DataFrame(user_rows)
    df_sess = pd.DataFrame(sess_rows)

    # Inject 1) ~1,450 bot traffic sessions (0-2s dwell or is_bot=1)
    n_bots = 1450
    bot_rows = []
    for b in range(1, n_bots + 1):
        bot_rows.append({
            "session_id": f"BOT{b:05d}",
            "user_id": f"USR{int(rng.integers(1, n_users + 1)):06d}",
            "session_date": (start_dt + pd.Timedelta(days=int(rng.integers(0, 70)))).strftime("%Y-%m-%d"),
            "variant": str(rng.choice(["control", "treatment"])),
            "device_type": "Desktop",
            "is_bot_traffic": 1,
            "dwell_seconds": int(rng.integers(0, 3)),
            "step_signup_started": 0,
            "step_activated": 0,
            "step_engaged": 0,
            "step_converted_paid": 0,
            "retained_d7": 0,
            "time_to_activate_sec": np.nan,
            "revenue_inr": 0.0,
        })

    # Inject 2) ~180 cross-assigned contaminated users (appearing in opposite variant)
    contam_sample = df_sess.sample(n=180, random_state=seed).copy()
    contam_sample["session_id"] = [f"CTM{i:04d}" for i in range(1, 181)]
    contam_sample["variant"] = np.where(contam_sample["variant"] == "control", "treatment", "control")

    # Inject 3) ~850 duplicate session pings
    dup_sample = df_sess.sample(n=850, random_state=seed + 1).copy()

    df_users.to_csv(RAW_DIR / "raw_users.csv", index=False)
    pd.concat([df_sess, pd.DataFrame(bot_rows), contam_sample, dup_sample], ignore_index=True).to_csv(
        RAW_DIR / "raw_sessions.csv", index=False
    )


def run_etl() -> dict:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    raw_users = pd.read_csv(RAW_DIR / "raw_users.csv")
    raw_sess = pd.read_csv(RAW_DIR / "raw_sessions.csv")

    raw_count = int(len(raw_sess))
    dup_removed = int(raw_sess.duplicated(subset=["session_id"]).sum())
    df = raw_sess.drop_duplicates(subset=["session_id"]).copy()

    bot_mask = (df["is_bot_traffic"] == 1) | (df["dwell_seconds"] < 4)
    bots_removed = int(bot_mask.sum())
    df = df[~bot_mask].copy()

    # Detect users exposed to both variants (experiment contamination)
    var_counts = df.groupby("user_id")["variant"].nunique()
    contam_users = set(var_counts[var_counts > 1].index)
    contam_rows_removed = int(df["user_id"].isin(contam_users).sum())
    df = df[~df["user_id"].isin(contam_users)].copy()

    clean_users = raw_users[raw_users["user_id"].isin(df["user_id"].unique())].copy()
    fact_sessions = df[[
        "session_id", "user_id", "session_date", "variant", "device_type", "dwell_seconds",
        "step_signup_started", "step_activated", "step_engaged", "step_converted_paid",
        "retained_d7", "time_to_activate_sec", "revenue_inr"
    ]]

    clean_users.to_csv(CLEAN_DIR / "dim_users.csv", index=False)
    fact_sessions.to_csv(CLEAN_DIR / "fact_funnel_sessions.csv", index=False)

    return {
        "raw_sessions": raw_count,
        "clean_sessions": int(len(fact_sessions)),
        "duplicate_pings_removed": dup_removed,
        "bot_sessions_removed": bots_removed,
        "contaminated_cross_variant_users": int(len(contam_users)),
        "contaminated_sessions_removed": contam_rows_removed,
    }


def execute_sql_suite() -> dict[str, pd.DataFrame]:
    db_path = OUT_DIR / "funnel_ab_analytics.db"
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    for csv_file in CLEAN_DIR.glob("*.csv"):
        pd.read_csv(csv_file).to_sql(csv_file.stem, conn, index=False, if_exists="replace")

    sql_text = SQL_PATH.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql_text.split(";") if s.strip() and not all(
        line.strip().startswith("--") or not line.strip() for line in s.strip().splitlines()
    )]

    results = {}
    out_lines = []
    for idx, stmt in enumerate(statements, start=1):
        df = pd.read_sql_query(stmt, conn)
        results[f"query_{idx}"] = df
        out_lines.append(f"=== QUERY {idx} ===\n{df.to_string(index=False)}\n")

    conn.close()
    (OUT_DIR / "query_results.txt").write_text("\n".join(out_lines), encoding="utf-8")
    return results


def _two_proportion_ztest(conv_c: int, n_c: int, conv_t: int, n_t: int) -> dict:
    p_c = conv_c / n_c
    p_t = conv_t / n_t
    p_pool = (conv_c + conv_t) / (n_c + n_t)
    se_pool = math.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n_c + 1.0 / n_t))
    z_stat = (p_t - p_c) / se_pool
    p_val = 2.0 * (1.0 - stats.norm.cdf(abs(z_stat)))

    se_unpooled = math.sqrt((p_c * (1.0 - p_c)) / n_c + (p_t * (1.0 - p_t)) / n_t)
    ci_low = (p_t - p_c) - 1.96 * se_unpooled
    ci_high = (p_t - p_c) + 1.96 * se_unpooled

    return {
        "control_rate_pct": round(p_c * 100, 2),
        "treatment_rate_pct": round(p_t * 100, 2),
        "absolute_lift_pp": round((p_t - p_c) * 100, 2),
        "relative_lift_pct": round(((p_t - p_c) / p_c) * 100, 1),
        "ci_95_pp": [round(ci_low * 100, 2), round(ci_high * 100, 2)],
        "z_statistic": round(z_stat, 3),
        "p_value": float(f"{p_val:.3e}"),
        "statistically_significant_95": bool(p_val < 0.05),
    }


def run_ab_statistics_and_visuals(audit: dict, query_results: dict[str, pd.DataFrame]) -> dict:
    df = pd.read_csv(CLEAN_DIR / "fact_funnel_sessions.csv")
    ctrl = df[df["variant"] == "control"]
    trt = df[df["variant"] == "treatment"]

    # 1. Sample Ratio Mismatch (SRM) check against 50/50 split
    srm_chi2, srm_p = stats.chisquare([len(ctrl), len(trt)], f_exp=[len(df) / 2, len(df) / 2])

    # 2. Hypothesis tests on Primary KPI (Paid Conversion) & Secondary KPI (Activation, D7 Retention)
    paid_test = _two_proportion_ztest(
        int(ctrl["step_converted_paid"].sum()), len(ctrl),
        int(trt["step_converted_paid"].sum()), len(trt),
    )
    act_test = _two_proportion_ztest(
        int(ctrl["step_activated"].sum()), len(ctrl),
        int(trt["step_activated"].sum()), len(trt),
    )
    ret_test = _two_proportion_ztest(
        int(ctrl["retained_d7"].sum()), len(ctrl),
        int(trt["retained_d7"].sum()), len(trt),
    )

    # 3. Dashboard Preview Visuals
    sns.set_theme(style="whitegrid")
    fig, axes = plt.subplots(2, 2, figsize=(15, 10), dpi=160)
    fig.suptitle(
        "Product Growth Funnel & A/B Experimentation Dashboard",
        fontsize=15, fontweight="bold", color="#1B2A4A", y=0.98
    )

    # Panel 1: Step-by-Step Funnel Drop-Off (Control vs Treatment)
    steps = ["Landing", "Signup Started", "Activated", "Engaged", "Paid Converted"]
    c_vals = [
        100.0,
        100.0 * ctrl["step_signup_started"].mean(),
        100.0 * ctrl["step_activated"].mean(),
        100.0 * ctrl["step_engaged"].mean(),
        100.0 * ctrl["step_converted_paid"].mean(),
    ]
    t_vals = [
        100.0,
        100.0 * trt["step_signup_started"].mean(),
        100.0 * trt["step_activated"].mean(),
        100.0 * trt["step_engaged"].mean(),
        100.0 * trt["step_converted_paid"].mean(),
    ]
    x = np.arange(len(steps))
    w = 0.36
    ax1 = axes[0, 0]
    ax1.bar(x - w / 2, c_vals, width=w, color="#94A3B8", label="Control (Legacy 5-Step)")
    ax1.bar(x + w / 2, t_vals, width=w, color="#1B2A4A", label="Treatment (Streamlined 2-Step)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(steps, fontsize=8.5, rotation=10)
    ax1.set_ylabel("% of Valid Sessions")
    ax1.set_title("Onboarding Funnel Conversion by Experiment Variant", fontweight="bold")
    ax1.legend()

    # Panel 2: Device Segment Lift (Mobile vs Desktop)
    q3 = query_results["query_3"]
    ax2 = axes[0, 1]
    x2 = np.arange(len(q3))
    ax2.bar(x2 - w / 2, q3["control_activation_pct"], width=w, color="#94A3B8", label="Control Activation %")
    ax2.bar(x2 + w / 2, q3["treatment_activation_pct"], width=w, color="#10B981", label="Treatment Activation %")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(q3["device_type"])
    ax2.set_ylabel("Activation Rate (%)")
    ax2.set_title("Device Segmentation: Mobile vs Desktop Activation Lift", fontweight="bold")
    for idx_r, row in enumerate(q3.itertuples()):
        ax2.text(
            idx_r + w / 2, row.treatment_activation_pct + 1.2,
            f"+{row.activation_pp_lift:.1f} pp", ha="center", fontweight="bold", color="#065F46"
        )
    ax2.set_ylim(0, q3["treatment_activation_pct"].max() * 1.25)
    ax2.legend()

    # Panel 3: Channel ROAS & Conversion Rate
    q4 = query_results["query_4"].sort_values("conversion_rate_pct", ascending=True)
    ax3 = axes[1, 0]
    bars3 = ax3.barh(q4["channel"], q4["conversion_rate_pct"], color="#3B82F6")
    ax3.set_title("Acquisition Channel Paid Conversion & ROAS", fontweight="bold")
    ax3.set_xlabel("Paid Conversion Rate (%)")
    for bar, row in zip(bars3, q4.itertuples()):
        roas_txt = "Organic (Zero CAC)" if pd.isna(row.roas_ratio) else f"{row.roas_ratio:.2f}x ROAS"
        ax3.text(
            bar.get_width() + 0.15, bar.get_y() + bar.get_height() / 2,
            f"{row.conversion_rate_pct:.2f}% ({roas_txt})", va="center", fontsize=8.5, fontweight="bold"
        )
    ax3.set_xlim(0, q4["conversion_rate_pct"].max() * 1.45)

    # Panel 4: Weekly Conversion Trend Control vs Treatment
    q5 = query_results["query_5"]
    ax4 = axes[1, 1]
    for var_name, grp in q5.groupby("variant"):
        color = "#94A3B8" if var_name == "control" else "#1B2A4A"
        ax4.plot(grp["session_week"], grp["conversion_rate_pct"], marker="o", linewidth=2, color=color, label=var_name.title())
    ax4.set_title("Weekly Paid Conversion Stability Check", fontweight="bold")
    ax4.set_ylabel("Conversion Rate (%)")
    ax4.tick_params(axis="x", rotation=30, labelsize=8)
    ax4.legend()

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(OUT_DIR / "eda_summary_charts.png", dpi=160)
    plt.close(fig)

    mobile_row = q3[q3["device_type"] == "Mobile"].iloc[0]
    desktop_row = q3[q3["device_type"] == "Desktop"].iloc[0]

    summary = {
        "etl_audit": audit,
        "srm_check": {
            "control_sessions": int(len(ctrl)),
            "treatment_sessions": int(len(trt)),
            "chi2_stat": round(float(srm_chi2), 4),
            "p_value": round(float(srm_p), 4),
            "srm_passed": bool(srm_p >= 0.01),
        },
        "primary_paid_conversion_test": paid_test,
        "activation_rate_test": act_test,
        "d7_retention_test": ret_test,
        "device_segmentation": {
            "mobile_activation_pp_lift": float(mobile_row["activation_pp_lift"]),
            "mobile_conversion_pp_lift": float(mobile_row["conversion_pp_lift"]),
            "desktop_activation_pp_lift": float(desktop_row["activation_pp_lift"]),
            "desktop_conversion_pp_lift": float(desktop_row["conversion_pp_lift"]),
        },
    }
    (OUT_DIR / "summary_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    generate_raw_datasets()
    audit = run_etl()
    query_results = execute_sql_suite()
    summary = run_ab_statistics_and_visuals(audit, query_results)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
