# Processed results

## Current study

| File or directory | Contents |
|---|---|
| [`mode_mix_post_audit/`](mode_mix_post_audit/) | The 938-facility Model A study. Start with [the 12 primary estimates](mode_mix_post_audit/primary_12.csv). |
| [Linkage sensitivity estimates](linkage_sensitivity/all_36_comparison.csv) | Step 13 refits Model A after two separate checks of uncertain facility links. |
| [`linkage_audit/`](linkage_audit/) | Facility matching audit used across analyses. |
| [Model A count audit](mode_mix_post_audit/data_audit.json) | Counts suppressed small values separately from unavailable impairment counts. |

## Shared source records

[CCN crosswalk](ccn_crosswalk.csv) · [Measure periods](irf_measure_periods.csv) · [PAC reference](pac_national_state_reference.csv)

## Historical dose studies

| Directory | Contents |
|---|---|
| [`analysis/`](historical_dose_v1/analysis/) and [`analysis_as_planned/`](historical_dose_v1/analysis_as_planned/) | Revised and as-planned dose results used by the dashboard and the S9 checks. |
| [`comparison/`](historical_dose_v1/comparison/) | Version comparison used by the historical dashboard. |
| [`function_outcomes/`](historical_dose_v1/function_outcomes/) and [`slp_check/`](historical_dose_v1/slp_check/) | Steps 09 and 11, using the earlier coding. |
| [S9 tertile comparisons](historical_dose_v1/s9_value_tertiles/s9_12_comparison.csv) | S9 is the historical sensitivity check that divides facilities into thirds by group/concurrent therapy share. Step 14 repeats it with equal shares kept together. |

In the [Step 01 cleaning audit](audit_log.csv), DQ-21 and DQ-22 record the historical rule that filled unavailable impairment counts with 5.

The historical dose ratio divides first-two-week therapy minutes by covered days across the stay. Model A uses therapy shares from the same window and distinguishes unavailable impairment counts from suppressed small counts. [Measurement audit](../../README.md#methodological-audit--pivot)

[Historical figures](../../reports/figures/historical/) · [Earlier output snapshots](https://github.com/shitingzhang/rehab-analytics/tree/14a4021262c552773a5b2c9315c5bcbbaddac9fd/data/processed) · [SQL output guide](../../docs/historical_sql_outputs.md)

## Reproduce the sensitivity checks

### Facility matching check

After steps 01 and 02, run `python src/check_linkage.py`, `python src/12_mode_mix_analysis.py` and `python src/13_linkage_sensitivity.py` from the repository root. L1 excludes 28 flagged links and L2 excludes a single link. In the public table, `L2_exclude_single_link` labels the single-link check. Adjusted q-values apply to the original Model A estimates. The two refits use unadjusted intervals and p-values.

### Historical S9 tertile check

After steps 01 and 02, run `python src/14_s9_value_tertiles.py` from the repository root. It uses the [as-planned `sensitivity.csv`](historical_dose_v1/analysis_as_planned/sensitivity.csv) and the [revised `sensitivity.csv`](historical_dose_v1/analysis/sensitivity.csv) as benchmarks. The 12 contrasts compare the middle and upper groups with the lowest group in each version. Intervals and p-values are unadjusted.
