# Power BI dashboard data

The **Therapy Mode & Mix** page shows the adjusted differences associated with a 10-percentage-point higher group or concurrent therapy share across 938 facilities. The charts below the summary compare all four therapy measures. The [Therapy estimate details page](../reports/figures/dashboard_therapy_details.png) gives all 12 estimates, their 95% confidence intervals and adjusted q-values. Both previews were exported from Power BI Desktop.

![Therapy Mode & Mix dashboard preview](../reports/figures/dashboard_therapy_mix.png)

## Use the results in Power BI

Import the CSVs in [`data/`](data/) using **Get data → Text/CSV**. Use `primary_12.csv` for the current study. Its estimates and interval limits are in percentage points for community discharge and readmission, and in thousands of dollars per stay for Medicare payment.

The other seven tables support the historical pages. `national_kpis.csv` and `state_summary.csv` describe the historical facility cohort. State-level measures are blank when fewer than three facilities contribute. `dose_effects.csv`, `dose_ladder.csv`, `sensitivity.csv`, and `exploratory_terms.csv` contain historical model results. `outcomes.csv` labels those outcomes.

The summary text boxes show the published model results. After a refit, refresh the charts and detail tables, then update the summary text to match the new estimates.

## Regenerate the exports

From the repository root, run steps [01 and 02](../README.md#reproduce-the-analysis) to build the local SQLite database, then run:

```sh
python src/10_dashboard_data.py
```

The script rebuilds the dashboard tables from the database and the checked-in results of steps 04, 06, 09, and 12. The [aggregate comparison table](../data/processed/comparison/2_primary_model_all_terms.csv) is included for the historical exploratory page. After refitting the current study in step 12, rerun step 10 to update the dashboard's results table.
