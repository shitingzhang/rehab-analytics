# Study design and changes to the analysis

## Source files

Download the FY 2024 [Medicare utilization file by geography and provider](https://data.cms.gov/provider-summary-by-type-of-service/medicare-post-acute-care-hospice/medicare-post-acute-care-utilization-inpatient-rehabilitation-facility-by-geography-and-provider) and the **September 23, 2026** release from the [CMS inpatient rehabilitation archive](https://data.cms.gov/provider-data/archived-data/inpatient-rehabilitation-facilities). Extract the three facility files listed below. Rename the four CSVs in `data/raw/` without opening and resaving them in a spreadsheet. The row counts exclude headers.

| Local filename | CMS dataset | Rows | Use in Model A |
|---|---|---:|---|
| `pac_irf_by_provider.csv` | [FY 2024 IRF by Geography and Provider](https://data.cms.gov/provider-summary-by-type-of-service/medicare-post-acute-care-hospice/medicare-post-acute-care-utilization-inpatient-rehabilitation-facility-by-geography-and-provider/api-docs) | 1,218 | Therapy minutes, stays, standardized payment and patient characteristics |
| `irf_general_information.csv` | [General Information](https://data.cms.gov/provider-data/dataset/7t8x-u3ir) | 1,222 | Ownership and facility identifiers |
| `irf_provider_data.csv` | [Provider Data](https://data.cms.gov/provider-data/dataset/v9e4-nwhh) | 79,430 | Quality rates and measure volumes |
| `irf_conditions.csv` | [Conditions](https://data.cms.gov/provider-data/topics/inpatient-rehabilitation-facilities) | 10,998 | Nine impairment counts per facility and their footnotes |

The [FY 2024 version](https://data.cms.gov/provider-summary-by-type-of-service/medicare-post-acute-care-hospice/medicare-post-acute-care-utilization-inpatient-rehabilitation-facility-by-geography-and-provider/api-docs) has identifier `17c8fb2d-427c-4b65-8296-200ac9a9f4a3`. Its 1,165 provider records cover October 2023 through September 2024. We set aside 53 state and national rows. Standardized payment per stay is `TOT_MDCR_STDZD_PYMT_AMT` divided by `TOT_EPSD_STAY_CNT`, rounded to the nearest dollar and modeled in thousands of dollars.

The [CMS release notes](https://www.cms.gov/medicare/quality/inpatient-rehabilitation-facility/irf-quality-public-reporting) date the two quality measures to October 2023 through September 2025. We use `I_019_02_DTC_RS_RATE` for community discharge and `I_017_01_PPR_PD_RSRR` for readmission. These rates include a year beyond the utilization window. [Measure periods](../data/processed/irf_measure_periods.csv)

Before cleaning, run `python src/_infra/input_provenance.py` to compare the four files with the SHA-256 hashes in the [published count audit](../data/processed/mode_mix_post_audit/data_audit.json). A mismatch can reflect a different release or a change in formatting. Check the release and the original downloads before comparing results. This check is separate from the checks on reporting periods in step 01 and on local input consistency in steps 02 and 12.

Step 01 reads identifiers as text to preserve leading zeros. It matches exact identifiers and builds a [crosswalk](../data/processed/ccn_crosswalk.csv) for lettered hospital unit identifiers. Step 12 reconstructs the therapy shares from reported minutes and the impairment shares from the original counts and footnotes. The historical fill rule in the cleaning audit applies to the earlier dose study.

The Conditions file and database must each contain all nine impairment categories. An individual facility with an incomplete profile remains eligible for Model B if it meets the other criteria. Model A combines the two spinal cord categories and uses “All other conditions” as the reference, leaving seven impairment shares in the regression.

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
