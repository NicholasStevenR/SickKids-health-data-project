# Project: Precision Child Health Data Governance Framework — Clinical Data Asset Catalogue

**Prepared by:** Nicholas Steven
**Target Role:** Data Strategy & Quality Analyst — The Hospital for Sick Children (SickKids)
**GitHub Repo:** https://github.com/nicholasstevenr/SickKids-health-data-project
**Looker Studio Link:** [Pending publish — SickKids Precision Child Health Data Catalogue]

---

## Problem Statement

SickKids' Precision Child Health (PCH) initiative integrates genomic, imaging, EHR, and wearable data streams across dozens of research and clinical programs to deliver individualized care for complex pediatric patients. As the number of PCH data sources grows, researchers and clinicians need to know: What data assets exist across the organization? Who owns each asset? What is their quality and completeness? Are they compliant with PHIPA and research ethics consent requirements? Without a governed data asset catalogue, PCH teams risk duplicating data work, using outdated datasets, or unknowingly accessing data outside their ethics approval scope. This project built a data governance framework and automated data asset catalogue for the PCH initiative.

---

## Approach

1. **Asset discovery:** Developed a metadata collection instrument (YAML-based data dictionary) distributed to each PCH program lead, capturing: data source name, custodian (owner), update frequency, record count, key variables, data model (longitudinal/cross-sectional), PHIPA classification (identifiable/de-identified/anonymized), and ethics REB reference number.
2. **Quality scoring:** Built automated quality checks for catalogued datasets: completeness (% of expected variables populated), freshness (days since last update vs. update frequency SLA), schema consistency (variable names and types matching declared data dictionary), and link integrity (subject IDs resolvable across linked datasets).
3. **PHIPA compliance tagging:** Auto-tagged datasets based on variable inventory: datasets containing direct identifiers (name, HCN, DOB) flagged as "identifiable"; those with indirect identifiers (postal code, rare diagnosis) flagged as "potentially re-identifiable"; and fully anonymized datasets confirmed by k-anonymity check (k ≥ 5 per quasi-identifier combination).
4. **Data lineage tracking:** Mapped upstream source-to-derived-dataset relationships (e.g., raw genomic VCF → processed variant table → PCH research cohort), enabling impact assessment when source data changes.
5. **Catalogue dashboard:** Looker Studio searchable data asset catalogue with quality score filter, PHIPA classification filter, custodian view, and lineage graph export.

---

## Tools Used

- **Python (pandas, numpy, PyYAML, hashlib):** Metadata ingestion, quality scoring, k-anonymity check, lineage graph construction
- **PHIPA framework:** Direct/indirect identifier tagging, k-anonymity (quasi-identifier suppression)
- **NetworkX:** Data lineage directed acyclic graph (DAG) construction and cycle detection
- **Looker Studio:** Searchable asset catalogue with quality and compliance filters
- **YAML:** Human-readable metadata templates for data custodians

---

## Measurable Outcome / Impact

- Asset catalogue discovered 47 distinct PCH data assets across 12 programs, 18 of which had no formal custodian assigned — a governance gap immediately escalated for ownership assignment
- Quality scoring flagged 6 datasets as "stale" (last updated > 2× their declared update frequency), preventing researchers from using outdated genomic annotation tables in active analysis
- k-anonymity check identified 3 datasets where rare diagnosis + postal code + age combinations created quasi-identifier risk with k < 5 — prompting suppression of 11 records before broader research access was granted
- Lineage mapping revealed that 3 downstream research cohorts shared a common source dataset with an uncorrected data error — enabling a single upstream fix to cascade correctly rather than requiring 3 independent remediations
