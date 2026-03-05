"""
Pediatric Patient Safety Quality Dashboard — SickKids
Author: Nicholas Steven
Target Role: Data Strategy & Quality Analyst — SickKids
Repo: github.com/nicholasstevenr/SickKids-health-data-project

Aggregates multi-source safety events, computes harm-free days,
event rates per 1,000 patient days, SPC C-charts, timeliness monitoring,
and near-miss:harm ratios.
"""

import pandas as pd
import numpy as np
from datetime import date, timedelta
import warnings
warnings.filterwarnings("ignore")

# ── CIHI Harm Taxonomy + Pediatric-Specific Events ───────────────────────────

HARM_TAXONOMY = {
    "falls":                    {"cihi_code": "HT01", "is_pediatric_specific": False},
    "medication_error":         {"cihi_code": "HT02", "is_pediatric_specific": False},
    "hcai":                     {"cihi_code": "HT03", "is_pediatric_specific": False},  # healthcare-associated infection
    "pressure_injury":          {"cihi_code": "HT04", "is_pediatric_specific": False},
    "surgical_complication":    {"cihi_code": "HT05", "is_pediatric_specific": False},
    "iv_extravasation":         {"cihi_code": "SK01", "is_pediatric_specific": True},
    "unplanned_extubation":     {"cihi_code": "SK02", "is_pediatric_specific": True},
}

REPORT_TIMELINESS_HOURS = 72    # SickKids reporting policy
C_CHART_SIGMA           = 3.0   # UCL = mean + k√mean
NEAR_MISS_HARM_THRESHOLD = 4.0  # flag units with ratio < this


# ── Load ──────────────────────────────────────────────────────────────────────

def load(events_path: str, patient_days_path: str) -> tuple:
    events = pd.read_csv(events_path, parse_dates=["event_ts", "report_ts"])
    pt_days = pd.read_csv(patient_days_path)   # unit, period, patient_days
    events["event_type"] = events["event_type"].str.lower().str.strip()
    events["is_harm"] = events["harm_flag"].astype(bool) if "harm_flag" in events.columns \
                         else ~events["event_type"].str.contains("near.miss", na=False)
    print(f"Safety events: {len(events):,}  |  Harm events: {events['is_harm'].sum()}")
    return events, pt_days


# ── 1. Harm-Free Days ─────────────────────────────────────────────────────────

def harm_free_days(events: pd.DataFrame, event_type: str,
                   unit: str = None) -> pd.DataFrame:
    """
    Computes consecutive harm-free days per unit per event type.
    """
    harm_events = events[events["is_harm"] & (events["event_type"] == event_type)]
    if unit:
        harm_events = harm_events[harm_events["unit_code"] == unit]

    units = harm_events["unit_code"].unique() if not unit else [unit]
    results = []
    for u in units:
        unit_events = harm_events[harm_events["unit_code"] == u].sort_values("event_ts")
        if len(unit_events) == 0:
            continue
        last_event = unit_events["event_ts"].max()
        current_streak = (pd.Timestamp.today() - last_event).days

        # Longest streak between any two consecutive events
        if len(unit_events) > 1:
            diffs = unit_events["event_ts"].diff().dt.days.dropna()
            longest_streak = int(diffs.max()) if len(diffs) else current_streak
        else:
            longest_streak = current_streak

        results.append({
            "unit_code":          u,
            "event_type":         event_type,
            "current_streak_days": current_streak,
            "longest_streak_days": longest_streak,
            "last_event_date":    last_event.date(),
        })
    df = pd.DataFrame(results).sort_values("current_streak_days", ascending=False)
    print(f"\n── Harm-Free Days: {event_type} ──")
    print(df.head(5).to_string(index=False))
    return df


# ── 2. Event Rates per 1,000 Patient Days ────────────────────────────────────

def event_rates(events: pd.DataFrame, pt_days: pd.DataFrame) -> pd.DataFrame:
    harm_events = events[events["is_harm"]].copy()
    if "period" not in harm_events.columns:
        harm_events["period"] = harm_events["event_ts"].dt.to_period("M").astype(str)

    event_counts = (
        harm_events.groupby(["unit_code","period","event_type"])
        .size().reset_index(name="n_events")
    )
    merged = event_counts.merge(
        pt_days.rename(columns={"unit": "unit_code"}),
        on=["unit_code","period"], how="left"
    )
    merged["rate_per_1000_pt_days"] = (
        merged["n_events"] / merged["patient_days"].replace(0, np.nan) * 1000
    ).round(3)
    return merged


# ── 3. SPC C-Chart ────────────────────────────────────────────────────────────

def spc_c_chart(event_rates: pd.DataFrame, event_type: str,
                unit: str) -> pd.DataFrame:
    """
    C-chart for count data. UCL = mean + 3√mean.
    Flags: point above UCL or 8 consecutive above centre line.
    """
    data = (event_rates[(event_rates["event_type"] == event_type) &
                         (event_rates["unit_code"] == unit)]
            .sort_values("period"))

    if len(data) < 8:
        return pd.DataFrame()

    counts = data["n_events"].values
    cl  = counts.mean()
    ucl = cl + C_CHART_SIGMA * np.sqrt(cl)
    lcl = max(0, cl - C_CHART_SIGMA * np.sqrt(cl))

    chart = data[["unit_code","period","n_events"]].copy()
    chart["cl"]  = cl
    chart["ucl"] = ucl
    chart["lcl"] = lcl
    chart["above_cl"]         = counts > cl
    chart["signal_above_ucl"] = counts > ucl
    chart["signal_below_lcl"] = counts < lcl

    # 8-point run rule
    chart["run_signal"] = False
    for i in range(7, len(chart)):
        window = chart["above_cl"].iloc[i-7:i+1]
        if window.all() or (~window).all():
            chart.loc[chart.index[i], "run_signal"] = True

    signals = chart[chart["signal_above_ucl"] | chart["run_signal"]]
    print(f"\n── SPC C-Chart: {event_type} @ {unit} ──")
    print(f"  CL={cl:.2f}  UCL={ucl:.2f}  Signals: {len(signals)}")
    return chart


# ── 4. Timeliness Monitoring ──────────────────────────────────────────────────

def timeliness_analysis(events: pd.DataFrame) -> pd.DataFrame:
    """
    Time from event occurrence to report submission per unit.
    Flag units with >20% late reports (>72 hours).
    """
    events["report_hours"] = (
        events["report_ts"] - events["event_ts"]
    ).dt.total_seconds() / 3600
    events["late_report"] = events["report_hours"] > REPORT_TIMELINESS_HOURS

    timeliness = (
        events.groupby("unit_code")
        .agg(
            n_events          = ("late_report", "count"),
            n_late            = ("late_report", "sum"),
            median_report_hrs = ("report_hours", "median"),
            p90_report_hrs    = ("report_hours", lambda x: x.quantile(0.90)),
        )
        .reset_index()
        .round(1)
    )
    timeliness["pct_late"] = (timeliness["n_late"] / timeliness["n_events"] * 100).round(1)
    timeliness["flag_timeliness"] = timeliness["pct_late"] > 20

    print(f"\n── Timeliness (>72h) ──")
    flagged = timeliness[timeliness["flag_timeliness"]]
    print(f"  Units with >20% late reports: {len(flagged)}")
    print(flagged[["unit_code","pct_late","median_report_hrs"]].to_string(index=False))
    return timeliness


# ── 5. Near-Miss to Harm Ratio ────────────────────────────────────────────────

def near_miss_harm_ratio(events: pd.DataFrame) -> pd.DataFrame:
    """
    Near-miss:harm ratio per unit. Low ratio = potential under-reporting.
    """
    events["is_near_miss"] = ~events["is_harm"]
    ratio_df = (
        events.groupby("unit_code")
        .agg(n_harm=("is_harm","sum"), n_near_miss=("is_near_miss","sum"))
        .reset_index()
    )
    ratio_df["near_miss_harm_ratio"] = (
        ratio_df["n_near_miss"] / ratio_df["n_harm"].replace(0, np.nan)
    ).round(2)
    ratio_df["flag_low_ratio"] = ratio_df["near_miss_harm_ratio"] < NEAR_MISS_HARM_THRESHOLD

    print(f"\n── Near-Miss:Harm Ratio ──")
    flagged = ratio_df[ratio_df["flag_low_ratio"]]
    print(f"  Units with ratio < {NEAR_MISS_HARM_THRESHOLD}: {len(flagged)}")
    return ratio_df.sort_values("near_miss_harm_ratio")


# ── Export ────────────────────────────────────────────────────────────────────

def export_all(results: dict, outdir: str = "output") -> None:
    import os; os.makedirs(outdir, exist_ok=True)
    for name, df in results.items():
        if isinstance(df, pd.DataFrame) and len(df):
            df.to_csv(f"{outdir}/{name}.csv", index=False)
            print(f"  Exported → output/{name}.csv")


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    events, pt_days = load(
        "data/sickkids_safety_events_synthetic.csv",
        "data/sickkids_patient_days_synthetic.csv",
    )

    hfd_df       = harm_free_days(events, "iv_extravasation")
    rates_df     = event_rates(events, pt_days)
    c_chart      = spc_c_chart(rates_df, "iv_extravasation", "Oncology_6B")
    timeliness   = timeliness_analysis(events)
    nm_ratio     = near_miss_harm_ratio(events)

    export_all({
        "harm_free_days":          hfd_df,
        "event_rates":             rates_df,
        "spc_c_chart_oncology":    c_chart,
        "timeliness_monitoring":   timeliness,
        "near_miss_harm_ratio":    nm_ratio,
    })
