"""Repeat the historical S9 models with tied therapy shares kept together.

Run from the repository root after steps 01 and 02. The two historical
sensitivity tables supplied with the repository provide the S9 benchmarks.
"""

import argparse
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

from _infra.input_provenance import require_database
from _infra.model_publication import current_result_dir, publish_batch
from irf_common import design, load_facility, prepare
from strict_regression import fit


HISTORICAL = Path("data/processed/historical_dose_v1")
OUT = HISTORICAL / "s9_value_tertiles"
VERSIONS = {"v1.2": "analysis_as_planned", "v1.3": "analysis"}
OUTCOMES = ("DTC", "RSRR", "PAY")
CONTRASTS = ["gt2", "gt3"]
FIT_COLUMNS = ["coef", "se", "ci_low", "ci_high", "p"]
TOLERANCE = 1e-6
REQUIRED = (
    "all_revised_model_terms.csv",
    "all_terms_comparison.csv",
    "s9_12_comparison.csv",
    "membership_private.csv",
    "group_diagnostics.json",
    "model_checks.json",
    "interpretation.txt",
)


def value_tertiles(values):
    values = pd.Series(values)
    if values.empty or not np.isfinite(values.to_numpy(dtype=float)).all():
        raise ValueError("Tertiles require nonempty finite input")
    groups, edges = pd.qcut(values, 3, labels=False, retbins=True, duplicates="raise")
    if set(groups.unique()) != {0, 1, 2}:
        raise ValueError("Three nonempty value-based groups cannot be formed")
    return groups, edges


def historical_model(planned):
    """Load step 04 with the settings for the selected historical version."""
    previous = sys.argv
    sys.argv = ["04_analysis.py"] + (["--as-planned"] if planned else [])
    try:
        path = Path(__file__).with_name("04_analysis.py")
        spec = importlib.util.spec_from_file_location("historical04", path)
        model = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(model)
        return model
    finally:
        sys.argv = previous


def with_tertiles(sample, groups):
    return sample.assign(gt2=groups.eq(1).astype(float), gt3=groups.eq(2).astype(float))


def check_fit(sample, outcome, estimates, matrix):
    reference = sm.OLS(sample[outcome].to_numpy(float), matrix).fit(
        cov_type="cluster",
        cov_kwds={"groups": pd.factorize(sample.state)[0], "use_correction": True},
        use_t=True,
    )
    errors = {
        "coef": float(np.max(np.abs(estimates.coef - reference.params))),
        "se": float(np.max(np.abs(estimates.se - reference.bse))),
        "ci": float(np.max(np.abs(estimates[["ci_low", "ci_high"]].to_numpy() - reference.conf_int()))),
        "p": float(np.max(np.abs(estimates.p - reference.pvalues))),
    }
    if not np.isfinite(list(errors.values())).all() or max(errors.values()) >= TOLERANCE:
        raise RuntimeError(f"Statsmodels mismatch: {errors}")
    return errors


def check_row_order(sample, outcome, terms, groups, estimates):
    errors = []
    for reordered in [sample.iloc[::-1], sample.sample(frac=1, random_state=2026)]:
        alternate_groups, _ = value_tertiles(reordered.group_therapy_share)
        pd.testing.assert_series_equal(groups, alternate_groups.reindex(sample.index))
        alternate, _, _ = fit(with_tertiles(reordered, alternate_groups), outcome, terms, True)
        differences = alternate[FIT_COLUMNS].to_numpy() - estimates[FIT_COLUMNS].to_numpy()
        error = float(np.max(np.abs(differences)))
        if not np.isfinite(error) or error >= TOLERANCE:
            raise RuntimeError(f"Reordering mismatch: {error}")
        errors.append(error)
    return errors


def build_results(destination):
    revised_terms, historical_terms, memberships, diagnostics, checks = [], [], [], [], []
    raw = load_facility()
    for version, folder in VERSIONS.items():
        model = historical_model(planned=version == "v1.2")
        facilities = prepare(raw, pac_fill=model.PAC)
        primary, _ = model.specs(facilities)["P  primary (+mode & mix)"]
        terms = [term for term in primary if term != "group10"] + CONTRASTS
        saved = pd.read_csv(HISTORICAL / folder / "sensitivity.csv")
        saved = saved.loc[saved.analysis.str.startswith("S9")].set_index(["outcome", "term"])

        for outcome, (column, _, _) in model.OUTCOMES.items():
            sample = facilities.dropna(subset=[column, "state", *primary]).copy()
            share = sample.group_therapy_share
            groups, edges = value_tertiles(share)
            historical_groups = pd.qcut(share.rank(method="first"), 3, labels=False)
            historical, _, _ = fit(with_tertiles(sample, historical_groups), column, terms, True)
            baseline_columns = ["coef", "ci_low", "ci_high", "p"]
            expected = saved.loc[outcome].loc[CONTRASTS]
            if not expected.n.eq(len(sample)).all() or not np.allclose(
                historical.loc[CONTRASTS, baseline_columns], expected[baseline_columns],
                atol=TOLERANCE, rtol=0,
            ):
                raise ValueError(f"Historical S9 results differ for {version} {outcome}")

            revised_sample = with_tertiles(sample, groups)
            matrix, _ = design(revised_sample, terms, True)
            revised, _, nstates = fit(revised_sample, column, terms, True)
            checks.append({
                "version": version,
                "outcome": outcome,
                "statsmodels_max_abs_errors": check_fit(revised_sample, column, revised, matrix),
                "reordered_max_abs_errors": check_row_order(sample, column, terms, groups, revised),
            })
            diagnostics.append({
                "version": version, "outcome": outcome, "n": len(sample), "states": nstates,
                "rank": int(np.linalg.matrix_rank(matrix)), "columns": matrix.shape[1],
                "edges": edges.tolist(), "sizes": groups.value_counts().sort_index().to_dict(),
                "changed_memberships": int(historical_groups.ne(groups).sum()),
            })
            memberships.append(pd.DataFrame({
                "ccn": sample.ccn, "share": share, "old_group": historical_groups, "revised_group": groups,
            }).assign(version=version, outcome=outcome))
            revised_terms.append(revised.reset_index().assign(
                version=version, outcome=outcome, n=len(sample), states=nstates,
            ))
            historical_terms.append(historical.reset_index().assign(version=version, outcome=outcome))

    revised = pd.concat(revised_terms, ignore_index=True)
    historical = pd.concat(historical_terms, ignore_index=True)
    comparison = revised.merge(
        historical, on=["version", "outcome", "term"],
        suffixes=("_revised", "_historical"), validate="one_to_one",
    )
    focus = comparison.loc[comparison.term.isin(CONTRASTS)].copy()
    focus["direction_same"] = np.sign(focus.coef_revised) == np.sign(focus.coef_historical)
    for suffix in ("historical", "revised"):
        focus[f"{suffix}_ci_excludes_zero"] = (focus[f"ci_low_{suffix}"] > 0) | (focus[f"ci_high_{suffix}"] < 0)

    revised.to_csv(destination / "all_revised_model_terms.csv", index=False)
    comparison.to_csv(destination / "all_terms_comparison.csv", index=False)
    focus.to_csv(destination / "s9_12_comparison.csv", index=False)
    pd.concat(memberships, ignore_index=True).to_csv(destination / "membership_private.csv", index=False)
    (destination / "group_diagnostics.json").write_text(json.dumps(diagnostics, indent=2), encoding="utf-8")
    (destination / "model_checks.json").write_text(json.dumps(checks, indent=2), encoding="utf-8")
    (destination / "interpretation.txt").write_text(
        "The original S9 split identical rounded shares when they occurred at a tertile boundary.\n"
        "Grouping by values keeps ties together and can produce unequal group sizes.\n"
        "Both sets of estimates use the historical dose models with unadjusted p values and intervals.\n",
        encoding="utf-8",
    )


def validate_outputs(folder):
    if {path.name for path in folder.iterdir()} != set(REQUIRED):
        raise ValueError("Incomplete S9 output set")
    result = pd.read_csv(folder / "s9_12_comparison.csv")
    keys = {(version, outcome) for version in VERSIONS for outcome in OUTCOMES}
    expected = {(version, outcome, term) for version, outcome in keys for term in CONTRASTS}
    actual = set(result[["version", "outcome", "term"]].itertuples(index=False, name=None))
    if len(result) != len(expected) or actual != expected:
        raise ValueError("S9 must report all twelve comparisons exactly once")
    for suffix in ("historical", "revised"):
        columns = [f"{column}_{suffix}" for column in FIT_COLUMNS]
        if not np.isfinite(result[columns].to_numpy()).all() or not result[f"p_{suffix}"].between(0, 1).all():
            raise ValueError("Invalid S9 estimates")

    members = pd.read_csv(folder / "membership_private.csv", dtype={"ccn": str})
    groups = json.loads((folder / "group_diagnostics.json").read_text(encoding="utf-8"))
    checks = json.loads((folder / "model_checks.json").read_text(encoding="utf-8"))
    for records in (groups, checks):
        if len(records) != len(keys) or {(row["version"], row["outcome"]) for row in records} != keys:
            raise ValueError("Missing model diagnostics")
    for info in groups:
        selected = members.loc[members.version.eq(info["version"]) & members.outcome.eq(info["outcome"])]
        if len(selected) != info["n"] or not selected.ccn.is_unique or selected.ccn.isna().any():
            raise ValueError("Invalid S9 membership")
        if selected.groupby("share").revised_group.nunique().max() != 1 or set(selected.revised_group) != {0, 1, 2}:
            raise ValueError("Equal values split or incomplete groups")
        if info["rank"] != info["columns"]:
            raise ValueError("Rank deficient S9 model")
    for info in checks:
        errors = [*info["statsmodels_max_abs_errors"].values(), *info["reordered_max_abs_errors"]]
        if not np.isfinite(errors).all() or max(errors) >= TOLERANCE:
            raise ValueError("S9 independent or row order check failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--show-current", action="store_true", help="Print the current successful result directory")
    if parser.parse_args().show_current:
        print(current_result_dir(OUT))
        return

    inputs = require_database() + [
        Path("src") / name
        for name in (
            "04_analysis.py", "14_s9_value_tertiles.py", "irf_common.py",
            "strict_regression.py", "_infra/model_publication.py",
        )
    ]
    inputs.extend(HISTORICAL / folder / "sensitivity.csv" for folder in VERSIONS.values())
    with publish_batch(OUT, REQUIRED, inputs) as destination:
        build_results(destination)
        validate_outputs(destination)
    print("Historical S9 results:", current_result_dir(OUT))


if __name__ == "__main__":
    main()
