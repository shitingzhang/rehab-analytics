"""Export historical dashboard tables and the current therapy-mix results for Power BI."""

from pathlib import Path
import re
from tempfile import TemporaryDirectory

import pandas as pd

from irf_common import label, load_facility, prepare

OUT_DIR = Path("dashboard/data")
P = Path("data/processed")
HISTORICAL = P / "historical_dose_v1"
MIN_STATE_N = 3
STATE_NAMES = dict(zip(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA "
    "PR RI SC SD TN TX UT VT VA WA WV WI WY".split(),
    ["Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware",
     "District of Columbia", "Florida", "Georgia", "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
     "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana",
     "Nebraska", "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota",
     "Ohio", "Oklahoma", "Oregon", "Pennsylvania", "Puerto Rico", "Rhode Island", "South Carolina", "South Dakota",
     "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington", "West Virginia", "Wisconsin", "Wyoming"]))
# approximate geographic centre of each state (latitude, longitude), so the map does not have to geocode names
STATE_CENTERS = {
    "AL": (32.81, -86.79), "AK": (61.37, -152.40), "AZ": (33.73, -111.43), "AR": (34.97, -92.37), "CA": (36.12, -119.68),
    "CO": (39.06, -105.31), "CT": (41.60, -72.76), "DE": (39.32, -75.51), "DC": (38.90, -77.03), "FL": (27.77, -81.69),
    "GA": (33.04, -83.64), "HI": (21.09, -157.50), "ID": (44.24, -114.48), "IL": (40.35, -88.99), "IN": (39.85, -86.26),
    "IA": (42.01, -93.21), "KS": (38.53, -96.73), "KY": (37.67, -84.67), "LA": (31.17, -91.87), "ME": (44.69, -69.38),
    "MD": (39.06, -76.80), "MA": (42.23, -71.53), "MI": (43.33, -84.54), "MN": (45.69, -93.90), "MS": (32.74, -89.68),
    "MO": (38.46, -92.29), "MT": (46.92, -110.45), "NE": (41.13, -98.27), "NV": (38.31, -117.06), "NH": (43.45, -71.56),
    "NJ": (40.30, -74.52), "NM": (34.84, -106.25), "NY": (42.17, -74.95), "NC": (35.63, -79.81), "ND": (47.53, -99.78),
    "OH": (40.39, -82.76), "OK": (35.57, -96.93), "OR": (44.57, -122.07), "PA": (40.59, -77.21), "PR": (18.22, -66.59),
    "RI": (41.68, -71.51), "SC": (33.86, -80.95), "SD": (44.30, -99.44), "TN": (35.75, -86.69), "TX": (31.05, -97.56),
    "UT": (40.15, -111.86), "VT": (44.05, -72.71), "VA": (37.77, -78.17), "WA": (47.40, -121.49), "WV": (38.49, -80.95),
    "WI": (44.27, -89.62), "WY": (42.76, -107.30)}

OUTCOMES = pd.DataFrame([
    ("DTC", "Discharge to community", "% (risk-standardized)", "higher", "confirmatory"),
    ("RSRR", "Potentially preventable readmission", "% (risk-standardized)", "lower", "confirmatory"),
    ("PAY", "Standardized Medicare payment per stay", "$1,000", "lower", "confirmatory"),
    ("FUNC", "Discharge function score", "% meeting expected score", "higher", "supplementary (RQ-A2)"),
    ("SELF", "Self-care at discharge", "% meeting expected score", "higher", "supplementary (RQ-A2)"),
    ("MOB", "Mobility at discharge", "% meeting expected score", "higher", "supplementary (RQ-A2)"),
], columns=["outcome", "outcome_name", "unit", "better", "role"])

VERSION = {"as": "v1.2 as planned (complete cases)", "corrected": "v1.3 historical dose model"}


def dose_effects():
    rows = []
    for folder, ver in [("analysis_as_planned", VERSION["as"]), ("analysis", VERSION["corrected"])]:
        d = pd.read_csv(HISTORICAL / folder / "dose_primary_holm.csv")
        rows.append(d.assign(version=ver))
    f = pd.read_csv(HISTORICAL / "function_outcomes/dose_function_holm.csv")
    rows.append(f.assign(version="v1.3 historical supplement (discharge function)"))
    d = pd.concat(rows, ignore_index=True)
    d["ci_excludes_0"] = (d["ci_low"] > 0) | (d["ci_high"] < 0)
    return d[["outcome", "version", "n", "coef", "ci_low", "ci_high", "p", "p_holm", "ci_excludes_0"]]


def by_version(name):
    rows = []
    for folder, ver in [("analysis_as_planned", VERSION["as"]), ("analysis", VERSION["corrected"])]:
        rows.append(pd.read_csv(HISTORICAL / folder / name).assign(version=ver))
    return pd.concat(rows, ignore_index=True)


def sensitivity():
    s = by_version("sensitivity.csv")
    prim = by_version("dose_primary_holm.csv").assign(analysis="Primary model (reference)")
    s = pd.concat([prim[s.columns.intersection(prim.columns)], s], ignore_index=True)
    s["term_label"] = s["term"].map(label)
    reference = s["analysis"].str.startswith("S8") & s["term"].eq("therapy10")
    s.loc[reference, "term_label"] = "Dose slope: non-profit / physician-owned reference group (+10 units)"
    s["ci_excludes_0"] = (s["ci_low"] > 0) | (s["ci_high"] < 0)
    # Display the reference first and sort sensitivity steps by number.
    names = list(dict.fromkeys(s["analysis"]))

    def key(a):
        m = re.match(r"S(\d+)([a-z]?)", a)
        return (0, 0, "") if m is None else (1, int(m.group(1)), m.group(2))
    order = {a: i + 1 for i, a in enumerate(sorted(names, key=lambda a: (key(a), names.index(a))))}
    s["analysis_order"] = s["analysis"].map(order)
    return s[["outcome", "version", "analysis", "analysis_order", "term", "term_label", "n", "coef", "ci_low",
              "ci_high", "p", "ci_excludes_0"]]


def exploratory_terms():
    t = pd.read_csv(HISTORICAL / "comparison/2_primary_model_all_terms.csv")
    t = t.rename(columns={"coef [corrected]": "coef", "ci_low [corrected]": "ci_low", "ci_high [corrected]": "ci_high",
                          "p [corrected]": "p", "q_BH [corrected]": "q_bh", "coef [as]": "coef_v12",
                          "coef [without]": "coef_without_dual_rural", "stable under fill 1 & 10": "stable_fill_1_10"})
    t["term_label"] = t["term"].map(label)
    t["class_letter"] = t["class"].str[0].where(t["term"] != "therapy10", "confirmatory")
    return t[["outcome", "term", "term_label", "class_letter", "class", "coef", "ci_low", "ci_high", "p", "q_bh",
              "coef_v12", "coef_without_dual_rural", "stable_fill_1_10"]]


def state_tables():
    d = prepare(load_facility())
    d["dtc"], d["rsrr"] = d["i_019_02_dtc_rs_rate"], d["i_017_01_ppr_pd_rsrr"]
    nat = pd.DataFrame([{
        "facilities": len(d), "states": d["state"].nunique(),
        "median_therapy_min_per_day": d["therapy_min_per_day"].median(), "median_dtc": d["dtc"].median(),
        "median_rsrr": d["rsrr"].median(), "median_std_pay_k": d["std_pay_k"].median(),
        "medicare_stays": d["tot_epsd_stay_cnt"].sum(),
    }])
    g = d.groupby("state")
    st = pd.DataFrame({
        "facilities": g.size(),
        "medicare_stays": g["tot_epsd_stay_cnt"].sum(),
        "median_therapy_min_per_day": g["therapy_min_per_day"].median(),
        "mean_dtc": g["dtc"].mean(), "mean_rsrr": g["rsrr"].mean(), "mean_std_pay_k": g["std_pay_k"].mean(),
        "pct_for_profit": 100 * g["for_profit"].mean(), "pct_hospital_unit": 100 * g["unit"].mean(),
    }).reset_index()
    small = st["facilities"] < MIN_STATE_N
    st.loc[small, st.columns[2:]] = float("nan")
    # A large state may still have fewer than three non-missing values for a measure.
    for target, source in {
        "medicare_stays": "tot_epsd_stay_cnt", "median_therapy_min_per_day": "therapy_min_per_day",
        "mean_dtc": "dtc", "mean_rsrr": "rsrr", "mean_std_pay_k": "std_pay_k",
        "pct_for_profit": "for_profit", "pct_hospital_unit": "unit",
    }.items():
        eligible = st["state"].map(g[source].count()) >= MIN_STATE_N
        st.loc[~eligible, target] = float("nan")
    st["shown"] = ~small
    st.insert(1, "state_name", st["state"].map(STATE_NAMES))
    st.insert(2, "location", st["state_name"] + ", United States")
    st.insert(3, "latitude", st["state"].map(lambda s: STATE_CENTERS[s][0]))
    st.insert(4, "longitude", st["state"].map(lambda s: STATE_CENTERS[s][1]))
    return nat, st


def main():
    primary = P / "mode_mix_post_audit/primary_12.csv"
    national, states = state_tables()
    historical = {
        "national_kpis": national,
        "state_summary": states,
        "dose_effects": dose_effects(),
        "dose_ladder": by_version("dose_ladder.csv"),
        "sensitivity": sensitivity(),
        "exploratory_terms": exploratory_terms(),
        "outcomes": OUTCOMES,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT_DIR) as temporary:
        staging = Path(temporary)
        for name, table in historical.items():
            table.round(4).to_csv(staging / f"{name}.csv", index=False, lineterminator="\n")
        staged_primary = staging / primary.name
        staged_primary.write_bytes(primary.read_bytes())
        for file in staging.glob("*.csv"):
            file.replace(OUT_DIR / file.name)
    print(f"Wrote {len(historical) + 1} dashboard tables to {OUT_DIR}")


if __name__ == "__main__":
    main()
