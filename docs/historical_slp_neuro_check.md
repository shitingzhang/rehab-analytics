# Historical analysis of speech-language pathology share and brain conditions

This historical supplement (step 11) asks whether facilities treating a larger share of patients with brain conditions reported a larger share of speech-language pathology (SLP) minutes. It was added after the earlier study results were reviewed. An initial unadjusted comparison of stroke share and SLP share had already yielded a correlation of 0.26 before the adjusted analysis combined the three brain-condition groups.

## Results

Across 1,071 facilities, a 10-percentage-point higher share of patients with stroke, traumatic brain injury or non-traumatic brain disease was associated with a **1.71-percentage-point higher SLP share** (95% CI 0.99 to 2.43). The three sensitivity estimates ranged from 1.50 to 1.81 percentage points. The CSVs round small p values to four decimal places, so a displayed value of `0.0` represents rounding. [Estimates](../data/processed/historical_dose_v1/slp_check/slp_brain_estimates.csv) · [Full model](../data/processed/historical_dose_v1/slp_check/model_full.csv) · [Run summary](../data/processed/historical_dose_v1/slp_check/slp_check_summary.txt)

The regression adjusts for facility setting, ownership, stay volume, HCC risk score, mean age and state fixed effects. Standard errors are clustered by state. The historical check used the expected positive direction and a 95% interval that excluded zero as its criterion. The clinical interpretation is limited to a facility-level association.

Step 11 uses the earlier impairment counts, which treated some unavailable counts as small counts. Therapy minutes and impairment counts also come from different reporting periods. The [study design](study_design.md#decisions-that-shaped-the-current-study) explains the later change to impairment coding in the current Model A study.

## Reproduce

From the repository root, [prepare the CMS inputs](study_design.md#source-files), run steps 01 and 02, then run:

```sh
python src/11_slp_neuro_check.py
```
