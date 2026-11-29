# Power BI dashboard data

The dashboard covers the historical dose analysis and the current study of therapy mode and discipline mix. The Therapy Mode & Mix page below was exported from Power BI Desktop. It shows all 12 Model A estimates for 938 facilities and their 95% confidence intervals.

![Therapy Mode & Mix dashboard preview](../reports/figures/dashboard_therapy_mix.png)

## Use the results in Power BI

Import the CSVs in [`data/`](data/) using **Get data → Text/CSV**. Use `primary_12.csv` for the current study. Its estimates and interval limits are in percentage points for community discharge and readmission, and in thousands of dollars per stay for Medicare payment.

The other seven tables support the historical pages. `national_kpis.csv` and `state_summary.csv` describe the historical facility cohort. State-level measures are blank when fewer than three facilities contribute. `dose_effects.csv`, `dose_ladder.csv`, `sensitivity.csv`, and `exploratory_terms.csv` contain historical model results. `outcomes.csv` labels those outcomes.

## Regenerate the exports

From the repository root, run steps [01 and 02](../README.md#reproduce-the-analysis) to build the local SQLite database, then run:

```sh
python src/10_dashboard_data.py
```

The script rebuilds the dashboard tables from the database and the checked-in results of steps 04, 06, 09, and 12. The [aggregate comparison table](../data/processed/comparison/2_primary_model_all_terms.csv) is included for the historical exploratory page. After refitting the current study in step 12, rerun step 10 to update the dashboard's results table.
