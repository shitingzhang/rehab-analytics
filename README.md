# Therapy mode and discipline mix in U.S. inpatient rehabilitation

How do facilities with a higher share of group or concurrent therapy compare on successful community discharge, potentially preventable readmission and Medicare payment? This study links four public CMS files covering 1,165 inpatient rehabilitation facilities. The primary analysis (**Model A**) uses **938 facilities** with a usable case-mix profile.

[All 12 Model A estimates](data/processed/mode_mix_post_audit/primary_12.csv) · [View the Power BI results page](reports/figures/dashboard_therapy_mix.png) · [Reproduce the analysis](#reproduce-the-analysis)

## Results

Each estimate compares facilities whose group/concurrent therapy share differs by **10 percentage points**, holding the other model variables fixed.

In the 938-facility sample, the median group/concurrent therapy share was **2.07%**, and the middle half of facilities had shares between **0.04% and 13.84%**. [Distribution by share band](docs/group_share_nonlinearity.md#exposure-support)

| Facility outcome | Adjusted difference | 95% confidence interval |
|---|---:|---:|
| Successful community discharge | +0.90 percentage points | +0.51 to +1.30 |
| Potentially preventable readmission | +0.15 percentage points | +0.09 to +0.22 |
| Standardized Medicare payment per stay | −$23 | −$353 to +$306 |

Both quality outcomes are CMS risk-standardized rates. Successful community discharge requires returning to the community and remaining alive without an unplanned readmission to an acute-care or long-term care hospital for 31 days after discharge. The second outcome is CMS's 30-day measure of potentially preventable hospital readmissions after discharge. [CMS measure specifications](https://www.cms.gov/medicare/quality/inpatient-rehabilitation-facility/irf-quality-reporting-measures-information)

![Adjusted associations of four therapy shares with community discharge, readmission and Medicare payment](reports/figures/model_a_forest.png)

The two rate associations met the Benjamini–Hochberg criterion across the 12 primary comparisons. The co-treatment estimate for readmission was smaller (+0.092 points per five-point higher share, adjusted q = 0.053). Intervals for physical therapy and speech-language pathology shares included zero for all three outcomes.

## Power BI dashboard

The **Therapy Mode & Mix** page shows all 12 Model A estimates and their 95% confidence intervals. [Dashboard preview and data](dashboard/README.md)

<a name="what-the-therapy-measures-capture"></a>

## Methodological Audit & Pivot

After reviewing the first results, I found that the dose measure mixed two recording windows and the impairment counts combined two CMS missing-data categories. Both choices affected what the regression could answer.

| Decision | Historical dose models (v1.2–v1.3) | Current study (Model A) |
|---|---|---|
| Main therapy measure | First-two-week therapy minutes divided by covered days across the full stay. A longer stay could lower the ratio even with the same recorded minutes. | Each therapy share divides category minutes by total therapy minutes from the same recording window. |
| Therapy categories | Group/concurrent therapy and co-treatment entered separately as covariates in the adjusted dose model. | Therapy mode and discipline shares are the main exposures. Co-treatment still has its own share. |
| CMS impairment counts | Both `Less than 11` and `Not Available` were filled with 5. | Use 5 for suppressed counts as a working value and leave unavailable counts missing. Refits with 1 and 10 test the fill assumption. |
| Analytic sample | Eligibility followed the earlier missing-data coding and differed by version and outcome. | Model A uses 938 facilities with calculable impairment profiles. Models B and C separate changes due to sample restriction from those due to case-mix adjustment. |

[Study decisions and timing](docs/study_design.md#decisions-that-shaped-the-current-study) · [Model A count audit](data/processed/mode_mix_post_audit/data_audit.json) · [Historical results](#historical-analyses)

## Methods and sensitivity analysis

Each facility contributes one observation. The regressions adjust for patient mix, ownership, facility setting, stay volume and state fixed effects. Intervals use standard errors clustered across 51 state-level groups. Two comparison models show how the results move when the eligible sample or the case-mix adjustment changes. [Main analysis code](src/12_mode_mix_analysis.py) · [Model comparisons](data/processed/mode_mix_post_audit/all_36_estimates.csv)

A session with two clinicians treating one patient is coded separately as co-treatment. The model uses occupational therapy as the reference for the physical therapy and speech-language pathology shares.

- **Influential facilities.** Removing one facility at a time gave group/concurrent estimates of +0.86 to +1.02 points for discharge across estimable deletions. [Model diagnostics](docs/model_a_diagnostics.md)
- **Suppressed counts.** Using 1, 5 or 10 for small impairment counts gave discharge estimates of +0.90 to +0.91 points per ten-point higher group/concurrent share. [Small-count sensitivity](docs/study_design.md#how-much-does-the-small-count-assumption-matter)
- **Sample selection.** Giving more weight to underrepresented settings and facility sizes moved the discharge estimate from +0.90 to +0.87 points. [Weighted regressions](docs/selection_weighted_regression.md)
- **Facility matching (step 13).** The two separate checks retained 910 and 937 facilities. The group/concurrent discharge estimate was +0.898 and +0.904 percentage points, compared with +0.904 in Model A. [All 36 comparison estimates](data/processed/linkage_sensitivity/all_36_comparison.csv) · [Reproduction](data/processed/README.md#facility-matching-check)
- **Payment and therapy-share curves.** A Gamma regression estimated a $17 lower payment per stay for the same ten-point contrast. A separate spline analysis found little evidence of curvature for any outcome. [Payment comparison](docs/payment_gamma_sensitivity.md) · [Therapy-share curves](docs/group_share_nonlinearity.md)

## Limitations

Because community discharge and readmission are reported separately at the facility level, these data cannot show whether the same patients experienced both outcomes or how an individual patient would respond to a change in treatment. The outcome and therapy reporting periods overlap only partly. Smaller hospital-based units were more likely to have missing impairment data, and referral patterns and patient severity may still account for some of the observed differences.

One hypothesis for patient-level follow-up is that facilities using more group or concurrent therapy admit more patients with better baseline mobility who are more likely to return home. A second is that earlier discharge may be associated with more readmissions, which could be tested using linked records on length of stay, discharge destination and readmission.

## Reproduce the analysis

For the current 938-facility analysis, place the [four CMS source files](docs/study_design.md#source-files) in `data/raw/`. Run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python src/01_data_quality_cms.py
python src/02_build_database.py
python src/12_mode_mix_analysis.py
python src/model_a_diagnostics.py
python -m unittest discover -s tests
```

The primary results are written to `data/processed/mode_mix_post_audit/` and figures to `reports/figures/`. Earlier dose outputs are under `data/processed/historical_dose_v1/` and `reports/figures/historical/`. Each linked sensitivity report includes its command. [Results directory guide](data/processed/README.md)

## Historical analyses

<details>
<summary>Earlier dose, screening and discharge function analyses</summary>

The [historical output archive](https://github.com/shitingzhang/rehab-analytics/tree/14a4021262c552773a5b2c9315c5bcbbaddac9fd/data/processed) preserves both versions of the screening results, the dose-model diagnostics and all seven descriptive SQL tables.

The [original readmission funnel plot](https://github.com/shitingzhang/rehab-analytics/blob/14a4021262c552773a5b2c9315c5bcbbaddac9fd/reports/figures/funnel_readmission.png) is also archived. Step 04 now generates the [plot aligned with the saved review flags](reports/figures/historical/readmission_rule_alignment.png).

- **Dose and screening (`04` and `05`).** After steps `01` and `02`, run `python src/check_linkage.py` to prepare the linkage audit. Run `04` and `05` with `--as-planned` for the original specification and again without the flag for the revised specification. [Earlier dose results](data/processed/historical_dose_v1/analysis/dose_primary_holm.csv) · [Historical v1.3 diagnostics](docs/historical_model_diagnostics.md)
- **Version comparison (`06`, desktop only).** `06_compare_versions.py` compares the original and revised outputs from `04` and `05`.
- **Discharge function (`09`, 1,061 facilities per outcome).** This exploratory analysis uses the historical v1.3 model. Run `python src/09_function_outcomes.py` after `02`. [Historical function results and forest plot](docs/historical_function_outcomes.md)
- **Speech-language therapy (`11`, 1,071 facilities).** Facilities with more patients with brain conditions reported a higher speech-language therapy share under the historical impairment coding. [Historical SLP analysis and results](docs/historical_slp_neuro_check.md)
- **Group/concurrent therapy tertiles (`14`).** Keeping equal shares together changed one estimate's sign. All 12 comparisons retained their original 95% interval status relative to zero. [Old and revised estimates](data/processed/historical_dose_v1/s9_value_tertiles/s9_12_comparison.csv) · [Reproduction](data/processed/README.md#historical-s9-tertile-check)

</details>

## Acknowledgments

I led the study and drew on my rehabilitation experience to distinguish co-treatment from group and concurrent therapy. I used AI tools to help implement and check analyses and draft documentation, and I reviewed the results and their interpretation.

Shiting Zhang
