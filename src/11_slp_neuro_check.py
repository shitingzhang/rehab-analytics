"""Reproduce the historical supplementary analysis of SLP share and brain conditions.

Run after steps 01 and 02. See docs/historical_slp_neuro_check.md for the specification
and how to interpret the results.
"""
import io
import os

import numpy as np
import pandas as pd

from _infra.input_provenance import require_database
from _infra.model_publication import fingerprint_inputs
from irf_common import fit, label, load_facility, prepare, sample_flow

OUT_DIR = "data/processed/historical_dose_v1/slp_check"
BRAIN = ["imp10_stroke", "imp10_brain_injury_traumatic", "imp10_brain_disease_or_condition_non_traumatic"]
OWN = ["for_profit", "government", "physician", "unit"]
COV = ["log_stays", "risk", "age"]
TERMS = ["brain10"] + OWN + COV
DUAL_RURAL = ["dual10", "dual_suppressed", "rural10", "rural_suppressed"]
buf = io.StringIO()


def out(*a):
    print(*a)
    print(*a, file=buf)


def add_vars(d):
    missing = [c for c in BRAIN if c not in d.columns]
    if missing:
        raise SystemExit(f"Impairment shares not found: {missing}")
    d = d.copy()
    d["slp_pct"] = 100 * d["slp_share"]
    d["brain10"] = d[BRAIN].sum(axis=1, min_count=len(BRAIN))     # missing if any of the three is missing
    return d


def simulation_check(seed=2026):
    """Known truth: +1.5 points of SLP share per +10 points of brain-condition share, with state effects."""
    rng = np.random.default_rng(seed)
    n, true = 1000, 1.5
    s = pd.DataFrame({"state": rng.choice([f"S{i}" for i in range(40)], n)})
    s["brain10"] = rng.uniform(1, 6, n)
    for c in OWN:
        s[c] = rng.integers(0, 2, n).astype(float)
    for c in COV:
        s[c] = rng.normal(0, 1, n)
    state_eff = s["state"].map(dict(zip(sorted(s["state"].unique()), rng.normal(0, 2, 40))))
    s["slp_pct"] = 10 + true * s["brain10"] + 0.5 * s["risk"] + state_eff + rng.normal(0, 3, n)
    t = fit(s, "slp_pct", TERMS, True)[0].loc["brain10"]
    ok = t.ci_low <= true <= t.ci_high and abs(t.coef - true) < 0.3
    out(f"Simulation check (true coefficient {true}): estimate {t.coef:.3f} [{t.ci_low:.3f}, {t.ci_high:.3f}] -> "
        f"{'OK' if ok else 'FAILED'}")
    if not ok:
        raise SystemExit("Simulation check failed: the model does not recover the known coefficient.")


def estimate(d, analysis, terms):
    s = d.dropna(subset=["slp_pct", "state"] + terms)
    tab = fit(s, "slp_pct", terms, True)[0]
    t = tab.loc["brain10"]
    return {"analysis": analysis, "n": len(s), "states": s["state"].nunique(), "coef": t.coef, "ci_low": t.ci_low,
            "ci_high": t.ci_high, "p": t.p}, tab


def main():
    sources = fingerprint_inputs(require_database())
    os.makedirs(OUT_DIR, exist_ok=True)
    out("SUPPLEMENTARY (H1, added after all main results were seen): SLP share vs brain-condition case mix.")
    simulation_check()

    raw = load_facility()
    d = add_vars(prepare(raw))
    s = d.dropna(subset=["slp_pct", "state"] + TERMS)
    out(f"\nSLP share: mean {s['slp_pct'].mean():.1f}%, SD {s['slp_pct'].std():.1f}; brain-condition share: mean "
        f"{10 * s['brain10'].mean():.1f}%, SD {10 * s['brain10'].std():.1f} (n = {len(s):,})")
    sample_flow(d, "slp_pct", TERMS, out)

    rows = []
    r, tab = estimate(d, "primary (suppressed counts filled with 5)", TERMS)
    rows.append(r)
    for fill in (1, 10):
        rows.append(estimate(add_vars(prepare(raw, fill=fill)), f"suppressed counts filled with {fill}", TERMS)[0])
    rows.append(estimate(d, "dual % and rural % added", TERMS + DUAL_RURAL)[0])
    res = pd.DataFrame(rows)
    if fingerprint_inputs(require_database()) != sources:
        raise RuntimeError("Database sources changed during analysis. Rebuild and retry.")
    res.round(4).to_csv(f"{OUT_DIR}/slp_brain_estimates.csv", index=False)
    full = tab.reset_index()
    full["label"] = full["term"].map(lambda t: "Brain-condition share (+10 pts)" if t == "brain10" else label(t))
    full[~full["term"].str.startswith("st_")].round(4).to_csv(f"{OUT_DIR}/model_full.csv", index=False)

    p = res.iloc[0]
    passed = p.coef > 0 and p.ci_low > 0
    out("\n=== Brain-condition share (+10 points) -> SLP share of therapy minutes (percentage points) ===")
    out(res[["analysis", "n", "coef", "ci_low", "ci_high", "p"]].round(3).to_string(index=False))
    out(f"\nPositive-control check: {'PASSED' if passed else 'NOT PASSED'} "
        f"(pre-specified: coefficient > 0 and 95% CI excludes 0, primary analysis)")
    out("\n=== Full model (other terms descriptive only) ===")
    show = full[~full["term"].str.startswith("st_") & (full["term"] != "Intercept")]
    out(show[["label", "coef", "ci_low", "ci_high", "p"]].round(3).to_string(index=False))
    out("\nCaveat: supplementary, facility-level, observational; impairment shares (Provider Data) and therapy minutes "
        "(PAC FY2024) come from different files and periods.")
    with open(f"{OUT_DIR}/slp_check_summary.txt", "w", encoding="utf-8") as fh:
        fh.write(buf.getvalue())
    print(f"\nSaved to {OUT_DIR}/")


if __name__ == "__main__":
    main()
