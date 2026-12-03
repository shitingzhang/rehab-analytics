"""Refit Model A at three values for CMS impairment counts reported as less than 11."""

import numpy as np
import pandas as pd
from statsmodels.stats.multitest import multipletests

from irf_common import imp_terms
from mode_mix_io import load_inputs, load_outcome_sample
from mode_mix_post_audit import ADJUST, EXPOSURES, OUTCOMES, checked_fit, construct


def main():
    _, members, primary = load_inputs()
    columns = ["coef", "ci_low", "ci_high", "p"]
    for fill in (1, 5, 10):
        cohort, _ = construct(small_count=fill)
        cohort = cohort.set_index("ccn")
        terms = EXPOSURES + ADJUST + imp_terms(cohort)
        estimates = []
        for outcome, y in OUTCOMES.items():
            sample = load_outcome_sample(cohort, members, "A_complete_composition", outcome)
            eligible = cohort.dropna(subset=["state", y, *terms])
            if set(eligible.index) != set(sample.index):
                raise ValueError(f"Small-count substitution changed membership for {outcome}")
            (fit, _, _), _, _ = checked_fit(sample, y, terms)
            rows = fit.loc[EXPOSURES, columns].copy()
            rows["outcome"] = outcome
            rows["facilities"] = len(sample)
            rows["with_small_count"] = sample.dx_n_suppressed_cells.gt(0).sum()
            estimates.append(rows.reset_index())
        results = pd.concat(estimates).set_index(["outcome", "term"])
        results["q_bh"] = multipletests(results.p, method="fdr_bh")[1]
        if fill == 5:
            ref = primary.rename(columns={"q_bh_primary_12": "q_bh"}).loc[results.index]
            if not np.allclose(results[columns + ["q_bh"]], ref[columns + ["q_bh"]], atol=1e-6, rtol=0):
                raise ValueError("The reference fill does not reproduce Model A")
        print(f"\nSuppressed count = {fill} (payment in $1,000 per stay)")
        print(results.to_string(float_format=lambda x: f"{x:.6f}"))


if __name__ == "__main__":
    main()
