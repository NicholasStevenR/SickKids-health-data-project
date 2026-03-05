"""
Precision Child Health Data Governance Framework — SickKids
Author: Nicholas Steven
Target Role: Data Strategy & Quality Analyst — SickKids
Repo: github.com/nicholasstevenr/SickKids-health-data-project

Automated data asset catalogue: metadata ingestion, quality scoring,
PHIPA compliance tagging, k-anonymity check, and lineage DAG.
"""

import pandas as pd
import numpy as np
import yaml
import os
import warnings
warnings.filterwarnings("ignore")

# ── PHIPA Classification Thresholds ──────────────────────────────────────────

DIRECT_IDENTIFIERS = ["patient_name", "hcn", "health_card_number", "ohip_number",
                       "sin", "address", "phone_number", "email"]
INDIRECT_IDENTIFIERS = ["postal_code", "fsa", "date_of_birth", "dob", "age_exact",
                          "rare_diagnosis_icd", "mrn", "employee_id"]
K_ANON_THRESHOLD = 5   # PHIPA re-identification risk threshold

QUALITY_SLA_MULTIPLIER = 2.0   # flag if days_since_update > 2× update_frequency_days


# ── 1. Metadata Ingestion ─────────────────────────────────────────────────────

def load_metadata_catalogue(catalogue_dir: str) -> pd.DataFrame:
    """
    Load YAML metadata files from data custodians.
    Each file: asset_name, custodian, update_freq_days, record_count,
               variables (list), phipa_class, reb_number, last_updated, data_model.
    """
    assets = []
    for fname in os.listdir(catalogue_dir):
        if not fname.endswith(".yaml"):
            continue
        with open(os.path.join(catalogue_dir, fname)) as f:
            meta = yaml.safe_load(f)
        meta["source_file"] = fname
        meta["variables_declared"] = len(meta.get("variables", []))
        assets.append(meta)

    if not assets:
        # Demo data if no YAML files present
        assets = _demo_assets()

    df = pd.DataFrame(assets)
    df["last_updated"] = pd.to_datetime(df.get("last_updated"), errors="coerce")
    print(f"Catalogue: {len(df)} data assets loaded across {df.get('custodian', pd.Series()).nunique()} custodians")
    return df


def _demo_assets() -> list:
    """Synthetic PCH data asset catalogue for demonstration."""
    from datetime import date, timedelta
    today = pd.Timestamp.today()
    return [
        {"asset_name": "PCH_Genomics_VCF_Raw",     "custodian": "Dr. Lee",    "update_freq_days": 90,  "record_count": 1200,  "variables": ["sample_id","chrom","pos","ref","alt"], "phipa_class": "de-identified", "reb_number": "REB-2021-0041", "last_updated": str((today - timedelta(days=180)).date()), "data_model": "longitudinal"},
        {"asset_name": "PCH_EHR_Demographics",     "custodian": "IT-BI",      "update_freq_days": 7,   "record_count": 8500,  "variables": ["mrn","patient_name","dob","postal_code","primary_dx"], "phipa_class": "identifiable",  "reb_number": "QI-exempt",     "last_updated": str((today - timedelta(days=3)).date()),   "data_model": "cross-sectional"},
        {"asset_name": "PCH_Wearable_HR",          "custodian": "Dr. Patel",  "update_freq_days": 1,   "record_count": 45000, "variables": ["study_id","timestamp","hr_bpm","spo2"], "phipa_class": "de-identified", "reb_number": "REB-2022-0118", "last_updated": str((today - timedelta(days=3)).date()),   "data_model": "longitudinal"},
        {"asset_name": "PCH_ImagingMRI_Reports",   "custodian": "Radiology",  "update_freq_days": 30,  "record_count": 3200,  "variables": ["accession_id","mrn","report_text","sequence_type"], "phipa_class": "identifiable",  "reb_number": "REB-2020-0052", "last_updated": str((today - timedelta(days=95)).date()),  "data_model": "cross-sectional"},
        {"asset_name": "PCH_Oncology_Cohort",      "custodian": None,         "update_freq_days": 14,  "record_count": 620,   "variables": ["study_id","diagnosis_group","treatment_arm","age","fsa"], "phipa_class": "de-identified", "reb_number": "REB-2023-0007", "last_updated": str((today - timedelta(days=10)).date()),  "data_model": "longitudinal"},
        {"asset_name": "PCH_Metabolomics",         "custodian": None,         "update_freq_days": 180, "record_count": 890,   "variables": ["sample_id","metabolite","concentration"], "phipa_class": "de-identified", "reb_number": "REB-2022-0201", "last_updated": str((today - timedelta(days=400)).date()), "data_model": "cross-sectional"},
    ]


# ── 2. Quality Scoring ────────────────────────────────────────────────────────

def quality_score(catalogue: pd.DataFrame, data_root: str = None) -> pd.DataFrame:
    """
    Quality dimensions:
    1. Freshness: days_since_update vs. SLA (update_freq_days × QUALITY_SLA_MULTIPLIER)
    2. Custodian assigned (boolean)
    3. Variables declared > 0
    4. REB number present
    Composite score 0-100.
    """
    today = pd.Timestamp.today()
    catalogue["days_since_update"] = (today - catalogue["last_updated"]).dt.days.fillna(9999)
    catalogue["freshness_sla_days"] = catalogue["update_freq_days"] * QUALITY_SLA_MULTIPLIER
    catalogue["flag_stale"] = catalogue["days_since_update"] > catalogue["freshness_sla_days"]

    catalogue["has_custodian"]      = catalogue["custodian"].notna()
    catalogue["has_variables"]      = catalogue["variables_declared"].fillna(0) > 0
    catalogue["has_reb"]            = catalogue["reb_number"].notna() & (catalogue["reb_number"] != "")

    # Freshness score: 100 if fresh, decay to 0 at 4× SLA
    catalogue["freshness_score"] = (
        100 * (1 - (catalogue["days_since_update"] /
                    (catalogue["freshness_sla_days"] * 2)).clip(0, 1))
    ).round(1)

    governance_score = (
        catalogue["has_custodian"].astype(int) +
        catalogue["has_variables"].astype(int) +
        catalogue["has_reb"].astype(int)
    ) / 3 * 100

    catalogue["quality_score"] = (
        0.6 * catalogue["freshness_score"] + 0.4 * governance_score
    ).round(1)

    catalogue["quality_tier"] = pd.cut(
        catalogue["quality_score"],
        bins=[0, 50, 70, 85, 100.1],
        labels=["Critical", "Needs Improvement", "Acceptable", "Good"],
        right=False
    )

    print(f"\n── Quality Scores ──")
    print(catalogue[["asset_name","quality_score","quality_tier","flag_stale"]].to_string(index=False))
    return catalogue


# ── 3. PHIPA Compliance Tagging ───────────────────────────────────────────────

def phipa_compliance_tag(catalogue: pd.DataFrame,
                          record_samples: dict = None) -> pd.DataFrame:
    """
    Auto-tag based on variable inventory. Override with k-anonymity check.
    """
    def _classify(row):
        vars_list = [v.lower() for v in (row.get("variables") or [])]
        declared  = str(row.get("phipa_class","")).lower()

        if any(d in vars_list for d in DIRECT_IDENTIFIERS):
            return "identifiable"
        elif any(i in vars_list for i in INDIRECT_IDENTIFIERS):
            return "potentially_re-identifiable"
        return declared or "de-identified"

    catalogue["phipa_auto_tag"] = catalogue.apply(_classify, axis=1)
    catalogue["phipa_mismatch"] = (
        catalogue["phipa_auto_tag"] != catalogue["phipa_class"].str.lower().fillna("")
    )
    flagged = catalogue[catalogue["phipa_mismatch"]]
    print(f"\n── PHIPA Tagging ──")
    print(f"  Mismatches (declared vs. auto-tagged): {len(flagged)}")
    return catalogue


# ── 4. k-Anonymity Check ──────────────────────────────────────────────────────

def k_anonymity_check(df: pd.DataFrame,
                       quasi_identifiers: list) -> dict:
    """
    Check if any quasi-identifier combination has group size < k.
    Flags records at re-identification risk.
    """
    qi_present = [q for q in quasi_identifiers if q in df.columns]
    if not qi_present:
        return {"k_min": None, "n_at_risk": 0, "at_risk_pct": 0}

    group_sizes = df.groupby(qi_present).size()
    k_min = int(group_sizes.min())
    n_at_risk = int(df.merge(
        group_sizes[group_sizes < K_ANON_THRESHOLD].reset_index().rename(columns={0: "_size"}),
        on=qi_present, how="inner"
    ).shape[0])

    result = {
        "quasi_identifiers_checked": qi_present,
        "k_min":       k_min,
        "k_threshold": K_ANON_THRESHOLD,
        "n_at_risk":   n_at_risk,
        "at_risk_pct": round(n_at_risk / max(len(df), 1) * 100, 2),
        "compliant":   k_min >= K_ANON_THRESHOLD,
    }
    print(f"\n── k-Anonymity (k_min={k_min}, threshold={K_ANON_THRESHOLD}) ──")
    print(f"  Records at re-id risk: {n_at_risk} ({result['at_risk_pct']}%)")
    return result


# ── 5. Data Lineage DAG ───────────────────────────────────────────────────────

def build_lineage_dag(lineage_edges: list) -> dict:
    """
    Build simple adjacency list from lineage_edges: [(source, derived), ...]
    Detect cycles (would indicate circular dependency).
    """
    graph = {}
    for src, drv in lineage_edges:
        graph.setdefault(src, []).append(drv)

    # DFS cycle detection
    visited, rec_stack = set(), set()
    def _has_cycle(node):
        visited.add(node)
        rec_stack.add(node)
        for neighbour in graph.get(node, []):
            if neighbour not in visited:
                if _has_cycle(neighbour):
                    return True
            elif neighbour in rec_stack:
                return True
        rec_stack.discard(node)
        return False

    cycles = any(_has_cycle(n) for n in graph if n not in visited)
    print(f"\n── Lineage DAG ──")
    print(f"  Nodes: {len(graph)}  Cycles detected: {cycles}")
    return {"graph": graph, "has_cycle": cycles, "n_nodes": len(graph)}


# ── Export ────────────────────────────────────────────────────────────────────

def export_all(results: dict, outdir: str = "output") -> None:
    os.makedirs(outdir, exist_ok=True)
    import json
    for name, obj in results.items():
        if isinstance(obj, pd.DataFrame):
            obj.to_csv(f"{outdir}/{name}.csv", index=False)
            print(f"  Exported → output/{name}.csv")
        elif isinstance(obj, dict):
            with open(f"{outdir}/{name}.json", "w") as f:
                json.dump({k: str(v) for k, v in obj.items()}, f, indent=2)
            print(f"  Exported → output/{name}.json")


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    catalogue = load_metadata_catalogue("data/pch_metadata_yamls/")
    catalogue = quality_score(catalogue)
    catalogue = phipa_compliance_tag(catalogue)

    # k-anonymity on the EHR demographics asset as example
    ehr_demo_path = "data/pch_ehr_demographics_sample.csv"
    if os.path.exists(ehr_demo_path):
        ehr = pd.read_csv(ehr_demo_path)
        k_result = k_anonymity_check(ehr, ["postal_code","dob","primary_dx"])
    else:
        k_result = {"note": "No sample data — provide pch_ehr_demographics_sample.csv"}

    # Example lineage edges
    lineage_edges = [
        ("PCH_Genomics_VCF_Raw",   "PCH_Variant_Table_Processed"),
        ("PCH_Variant_Table_Processed", "PCH_Oncology_Cohort"),
        ("PCH_EHR_Demographics",   "PCH_Oncology_Cohort"),
        ("PCH_Wearable_HR",        "PCH_Cardiac_Research_Cohort"),
    ]
    lineage = build_lineage_dag(lineage_edges)

    export_all({
        "pch_data_catalogue": catalogue,
        "k_anonymity_result": k_result,
        "lineage_summary":    lineage,
    })
