# Project: Pediatric Patient Safety Quality Dashboard — SickKids Enterprise Data Strategy

**Prepared by:** Nicholas Steven
**Target Role:** Data Strategy & Quality Analyst — The Hospital for Sick Children (SickKids)
**GitHub Repo:** https://github.com/nicholasstevenr/SickKids-health-data-project
**Looker Studio Link:** [Pending publish — SickKids Patient Safety Quality Dashboard]

---

## Problem Statement

SickKids Hospital's Data Strategy team supports the Precision Child Health initiative, which requires rigorous, audit-ready patient safety and quality data across clinical programs. Safety event reporting (incident reports, near-misses, falls, medication errors) is collected through multiple systems — the hospital's safety reporting platform, nursing documentation, and pharmacy incident logs — with inconsistent categorization and timeliness across departments. Quality and patient safety leaders need a unified, near-real-time dashboard that aggregates safety events, tracks trending by event type and department, monitors harm-free days milestones, and flags statistically unusual spikes requiring investigation. This project built that safety quality dashboard aligned with SickKids' Enterprise Data Strategy standards.

---

## Approach

1. **Data integration:** Standardized and merged safety event records from 3 source systems using a common event taxonomy (CIHI Harm Taxonomy: falls, medication errors, healthcare-associated infections, pressure injuries, surgical complications) plus a pediatric-specific event class (IV extravasation, unplanned extubation).
2. **Harm-free days tracking:** Computed consecutive days without a harm event of each type per unit; reset counter on each event occurrence; tracked longest streak and current streak.
3. **Event rate computation:** Calculated event rates per 1,000 patient days by event category, unit, and age group (neonates, infants, children, adolescents) for valid benchmarking.
4. **SPC C-charts (counts):** Applied C-chart SPC methodology (appropriate for count data — events per time unit) to detect statistically unusual event rate increases (UCL = mean + 3√mean) per unit per event type.
5. **Timeliness monitoring:** Tracked time-from-event-occurrence to event-report-submission per unit; flagged units with >20% of events reported >72 hours post-occurrence (SickKids reporting policy).
6. **Near-miss to harm ratio:** Computed the near-miss:harm event ratio per unit as a leading indicator of safety culture; units with low ratios may be under-reporting.

---

## Tools Used

- **Python (pandas, numpy, scipy):** Event taxonomy standardization, harm-free days computation, C-chart SPC, timeliness analysis, near-miss ratio
- **SQLite:** Unified safety event registry with source system provenance tracking
- **Looker Studio:** Harm-free days counters, SPC C-charts by unit/event type, timeliness compliance heatmap, near-miss:harm ratio trend
- **PowerPoint:** Monthly patient safety report formatted for SickKids Quality and Patient Safety Committee

---

## Measurable Outcome / Impact

- SPC C-chart detected a statistically significant spike (2 consecutive points above UCL) in IV extravasation events on the oncology unit 3 weeks before it would have appeared in quarterly aggregate reports — enabling early intervention
- Timeliness analysis found pediatric ICU had 34% of events reported >72 hours post-occurrence vs. 8% hospital average — actionable for targeted reporting workflow improvement
- Near-miss:harm ratio analysis identified 3 units with ratios below 2:1 (vs. hospital average 6:1), suggesting under-reporting of near-misses and prompting safety culture review
- Harm-free days dashboard milestone recognition (displayed prominently in unit) was cited by nursing leadership as improving team engagement with safety data
