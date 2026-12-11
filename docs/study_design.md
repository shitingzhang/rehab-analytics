# Study design and changes to the analysis

## Source files

The facility is the unit of observation. Download the four original CMS CSVs and give them the names below in `data/raw/`. Keep facility identifiers as text so that leading zeros are preserved.

| Filename | Release |
|---|---|
| `pac_irf_by_provider.csv` | FY 2024 (2023-10 to 2024-09), [Medicare Post-Acute Care Utilization, Inpatient Rehabilitation Facility by Geography and Provider](https://data.cms.gov/provider-summary-by-type-of-service/medicare-post-acute-care-hospice/medicare-post-acute-care-utilization-inpatient-rehabilitation-facility-by-geography-and-provider) |
| `irf_general_information.csv` | September 2026 refresh, IRF General Information in the [CMS Provider Data Catalog](https://data.cms.gov/provider-data/topics/inpatient-rehabilitation-facilities) |
| `irf_provider_data.csv` | September 2026 refresh, IRF Provider Data in the same catalog |
| `irf_conditions.csv` | September 2026 refresh, IRF Conditions in the same catalog |

The utilization file covers October 2023 through September 2024. CMS released the September 2026 IRF refresh on September 23, 2026. The two risk-standardized quality measures cover October 2023 through September 2025. The payment outcome is standardized Medicare payment per stay. [CMS release notes](https://www.cms.gov/medicare/quality/inpatient-rehabilitation-facility/irf-quality-public-reporting)

## Sample and model comparisons

Of 1,165 facilities in the utilization file, 1,077 were linked to the outcome dataset. Before requiring calculable impairment composition, 1,063 were eligible for the two quality models and 1,065 for payment. The main model included 938 facilities for each outcome.

| Model | Sample | Case-mix adjustment |
|---|---|---|
| A | Facilities with calculable impairment shares | Includes impairment shares |
| B | All otherwise eligible facilities | Omits impairment shares |
| C | The Model A facilities | Omits impairment shares |

Comparing B with C describes how estimates change when the sample is restricted. Comparing C with A shows the change when impairment shares enter the regression on the same facilities. All models include the four therapy measures, ownership, setting, age, HCC risk, dual eligibility and rural percentages and their suppression indicators, log stay volume and state fixed effects. The Benjamini–Hochberg adjustment covers the 12 Model A therapy estimates across the three outcomes. The `q_bh_primary_12` column is blank for Models B and C.

## Decisions that shaped the current study

| Decision and timing | Reason | Consequence |
|---|---|---|
| Keep co-treatment and group/concurrent therapy separate in both studies | Co-treatment involves clinicians working with the same patient. Group and concurrent treatment describe how a clinician delivers therapy across patients. | The earlier dose model included separate mode covariates. Model A makes same-window therapy shares the exposures of interest. |
| Revisit the daily-dose question after the earlier results were available | First-two-week therapy minutes and full-stay covered days measure different windows. | The current exploratory question uses shares of recorded minutes. The historical ratio and estimates remain available. |
| Rebuild the impairment composition after auditing the CMS footnotes | CMS distinguishes a suppressed small count from unavailable information. | A suppressed count of 1–10 is assigned the working midpoint of 5. An unavailable or absent category leaves the full composition unknown. |
| Examine influence, selection, payment scale and curvature after seeing Model A | A subset of otherwise eligible facilities lacked calculable impairment shares, and high-payment facilities had larger residuals. | The four sensitivity analyses have separate reports. Primary estimates and their original adjustment for multiple testing are reported together. |

Of the 125 otherwise eligible facilities excluded from the community discharge and readmission models, 95.2% were hospital-based units, compared with 60.0% of the 938 retained facilities. The [sample comparison](../data/processed/mode_mix_post_audit/retained_excluded_characteristics.csv) also reports age, risk, size and ownership.

## How much does the small-count assumption matter?

Of the 938 facilities in Model A, 647 had at least one impairment count reported as `Less than 11`. The main analysis uses 5 as an approximation for these counts. This follow-up uses 1 and 10 to check the two ends of the reported range. Each fit keeps the original facilities and leaves unavailable counts missing. The table gives adjusted differences and 95% confidence intervals for a 10-percentage-point higher group or concurrent therapy share.

| Assumed count | Successful community discharge (pp) | Potentially preventable readmission (pp) | Medicare payment per stay |
|---|---:|---:|---:|
| 1 | +0.910 [0.524, 1.296] | +0.156 [0.090, 0.222] | −$28 [−$357, +$301] |
| 5 (primary) | +0.904 [0.513, 1.295] | +0.153 [0.087, 0.218] | −$23 [−$353, +$306] |
| 10 | +0.897 [0.503, 1.292] | +0.149 [0.083, 0.216] | −$24 [−$356, +$309] |

Both rate associations met the 5% Benjamini–Hochberg threshold under all three assumptions, and each payment interval included zero. For a five-point higher co-treatment share, the readmission estimate also moved little (+0.094, +0.092 and +0.092 pp), although its adjusted q-value crossed 0.05 (0.046, 0.053 and 0.060). Each adjustment covers the same 12 therapy comparisons within one scenario.

After step 12, run `python src/small_count_sensitivity.py` to print all estimates, 95% intervals and adjusted q-values.
