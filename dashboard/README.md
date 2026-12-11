# Power BI dashboard data

The **Therapy Mode & Mix** page shows the adjusted differences associated with a 10-percentage-point higher group or concurrent therapy share across 938 facilities. The charts below the summary compare all four therapy measures. The [Therapy estimate details page](../reports/figures/dashboard_therapy_details.png) gives all 12 estimates, their 95% confidence intervals and adjusted q-values. Both previews were exported from Power BI Desktop.

![Therapy Mode & Mix dashboard preview](../reports/figures/dashboard_therapy_mix.png)

## Use the results in Power BI

Import the CSVs in [`data/`](data/) using **Get data → Text/CSV**.

### Current study table

| File | Contents |
|---|---|
| [`primary_12.csv`](data/primary_12.csv) | Twelve Model A estimates and intervals. Quality outcomes use percentage points. Standardized payment uses thousands of dollars per stay. |

### Historical reference tables

| File | Contents |
|---|---|
| [`national_kpis.csv`](data/national_kpis.csv) | National summary of the historical facility cohort |
| [`state_summary.csv`](data/state_summary.csv) | State summaries. Measures are blank when fewer than three facilities contribute. |
| [`dose_effects.csv`](data/dose_effects.csv) | v1.2 and v1.3 dose estimates and the v1.3 discharge function supplement |
| [`dose_ladder.csv`](data/dose_ladder.csv) | Historical dose estimates across adjustment sets |
| [`sensitivity.csv`](data/sensitivity.csv) | Historical sensitivity estimates |
| [`exploratory_terms.csv`](data/exploratory_terms.csv) | Historical exploratory coefficients and version comparisons |
| [`outcomes.csv`](data/outcomes.csv) | Labels for the historical outcomes |

The exports label the revised dose results as `v1.3 historical dose model`. The historical dose coefficients compare facilities on the recorded-minutes-per-covered-day ratio. The current estimates compare therapy shares from the same recording window. Interpret the two sets of coefficients in their own units and sample definitions.

The summary text boxes show the published model results. After a refit, refresh the charts and detail tables, then update the summary text to match the new estimates.

## Regenerate the exports

From the repository root, run steps [01 and 02](../README.md#reproduce-the-analysis) to build the local SQLite database, then run:

```sh
python src/10_dashboard_data.py
```

The script rebuilds the dashboard tables from the database and the checked-in results of steps 04, 06, 09, and 12. The [aggregate comparison table](../data/processed/historical_dose_v1/comparison/2_primary_model_all_terms.csv) is included for the historical exploratory page. After refitting the current study in step 12, rerun step 10 to update the dashboard's results table.
