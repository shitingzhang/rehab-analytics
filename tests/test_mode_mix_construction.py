import sys
import unittest
from contextlib import redirect_stdout
from importlib import import_module
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import irf_common as legacy
from _infra import input_provenance as provenance
from mode_mix_io import load_inputs, load_outcome_sample
from mode_mix_post_audit import (
    IMPAIRMENT_GROUPS, checked_fit, condition_tables, construct, minute_exposures,
)

cleaning = import_module("01_data_quality_cms")


def fixture(values, notes=None, groups=None):
    groups = groups or ["a", "b"]
    return pd.DataFrame(
        {
            "CMS Certification Number (CCN)": ["000001"] * len(values),
            "Condition": groups,
            "Count": values,
            "Footnote": notes or ["-"] * len(values),
        }
    )


class SourceTests(unittest.TestCase):
    def test_wrong_utilization_release(self):
        for field, value in [("year", "2025"), ("year_type", "CY"), ("srvc_ctgry", "SNF")]:
            pac = pd.DataFrame({"year": ["2024"] * 2, "year_type": "FY", "srvc_ctgry": "IRF"})
            pac.loc[1, field] = value
            with self.subTest(field=field), patch.object(cleaning, "read_raw", return_value=pac):
                with self.assertRaisesRegex(ValueError, "FY 2024"):
                    cleaning.clean_pac(cleaning.Audit())

    def setUp(self):
        self.qrp = pd.DataFrame({
            "ccn": "000001", "footnote": "-", "start_date": "10/01/2023", "end_date": "09/30/2025",
            "measure_code": ["I_019_02_DTC_RS_RATE", "I_017_01_PPR_PD_RSRR", "I_011_05_OBS_RATE"],
            "score": ["64", "8", "101"],
        })

    def clean_scores(self, rows):
        with (
            TemporaryDirectory() as tmp,
            patch.object(cleaning, "PROCESSED_DIR", tmp),
            patch.object(cleaning, "read_raw", return_value=rows.copy()),
            redirect_stdout(StringIO()),
        ):
            wide = cleaning.clean_qrp(cleaning.Audit(), {})
            long = pd.read_csv(Path(tmp) / "irf_qrp_long_clean.csv")
        return wide.iloc[0], long

    def test_invalid_score_only_masks_its_own_measure(self):
        wide, long = self.clean_scores(pd.concat([self.qrp, self.qrp.iloc[[0]]], ignore_index=True))
        self.assertEqual(len(long), 3)
        self.assertTrue(pd.isna(long.score_num.iloc[2]))
        self.assertTrue(pd.isna(wide.i_011_05_obs_rate))
        self.assertEqual((wide.i_019_02_dtc_rs_rate, wide.i_017_01_ppr_pd_rsrr), (64, 8))

    def test_conflicting_scores_rejected_in_either_order(self):
        conflict = self.qrp.iloc[[0]].assign(score="67")
        for rows in ([self.qrp, conflict], [conflict, self.qrp]):
            with self.assertRaisesRegex(ValueError, "Conflicting QRP"):
                self.clean_scores(pd.concat(rows, ignore_index=True))

    def test_main_quality_measures_must_cover_the_study_period(self):
        self.qrp.loc[0, "start_date"] = "10/01/2024"
        for rows in (self.qrp, self.qrp.iloc[1:]):
            with self.assertRaisesRegex(ValueError, "I_019_02_DTC_RS_RATE"):
                self.clean_scores(rows)

    def test_missing_receipts_stop_cohort_construction(self):
        with TemporaryDirectory() as tmp, self.assertRaisesRegex(RuntimeError, "clean_provenance"):
            construct(Path(tmp))

    def test_replaced_sources_and_database_fail_before_model_reads(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in (*provenance.DB_INPUTS, provenance.DB):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"original")
            with provenance.recorded_stage("clean", root):
                pass
            with provenance.recorded_stage("database", root):
                pass
            provenance.require_database(root)
            for name in (*provenance.RAW, provenance.DB, "data/processed/ccn_crosswalk.csv"):
                with self.subTest(name=name):
                    path = root / name
                    path.write_bytes(b"replacement")
                    with self.assertRaisesRegex(RuntimeError, "changed"):
                        construct(root)
                    path.write_bytes(b"original")

    def test_stroke_required_in_database_and_conditions_file(self):
        groups = [g for g in IMPAIRMENT_GROUPS if g != "stroke"]
        data = pd.DataFrame({"ccn": ["000001"], **{"dx_pct_" + g: [10] for g in groups}})
        with (
            patch("mode_mix_post_audit.source_hashes", return_value={}),
            patch.object(legacy, "load_facility", return_value=data),
        ):
            with self.assertRaisesRegex(ValueError, "Database.*stroke"):
                construct()
            data["dx_pct_stroke"] = 20
            raw = fixture(["15"] * len(groups), groups=groups)
            mapping = pd.DataFrame({"source_id": ["000001"], "ccn": ["000001"]})
            with (
                patch.object(legacy, "prepare", return_value=data),
                patch.object(pd, "read_csv", side_effect=[raw, mapping]),
            ):
                with self.assertRaisesRegex(ValueError, "CMS Conditions.*stroke"):
                    construct()


class ConstructionTests(unittest.TestCase):
    def test_p_adjustments_reject_invalid_tests(self):
        for method in ("holm", "fdr_bh"):
            for invalid in (np.nan, np.inf, -0.1, 1.1):
                with self.subTest(method=method, invalid=invalid), self.assertRaises(ValueError):
                    legacy.adjusted_pvalues([0.001, 0.002, invalid], method)
        np.testing.assert_allclose(legacy.holm([0.001, 0.002, 1]), [0.003, 0.004, 1])

    def test_report_inputs_preserve_identifiers_and_membership_order(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cohort_csv = root / "cohort_private.csv"
            cohort_csv.write_text("ccn\n000001\n000002\n", encoding="utf-8")
            (root / "model_membership_private.csv").write_text(
                "ccn,model,outcome\n000002,A,PAY\n000001,B,PAY\n000001,A,DTC\n000001,A,PAY\n",
                encoding="utf-8",
            )
            (root / "primary_12.csv").write_text("outcome,term\nPAY,group10\n", encoding="utf-8")
            cohort, members, _ = load_inputs(root)
            sample = load_outcome_sample(cohort, members, "A", "PAY")
            self.assertEqual(list(sample.index), ["000002", "000001"])
            for invalid in ("000002", "999999", None):
                with self.subTest(invalid=invalid):
                    bad = members.copy()
                    bad.loc[3, "ccn"] = invalid
                    with self.assertRaises(ValueError):
                        load_outcome_sample(cohort, bad, "A", "PAY")
            cohort_csv.write_text("ccn\n000001\n000001\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_inputs(root)

    def test_true_small_count_only(self):
        t = condition_tables(fixture(["100", "Less than 11"], ["-", "1"]), ["a", "b"])
        self.assertEqual(t["counts"].loc["000001", "b"], 5)
        self.assertAlmostEqual(t["total"].iloc[0], 105)

    def test_unavailable_not_renormalized(self):
        t = condition_tables(fixture(["100", "Not Available"], ["-", "2"]), ["a", "b"])
        self.assertTrue(t["model_pct"].isna().all(axis=None))
        self.assertEqual(t["counts"].iloc[0, 0], 100)
        self.assertEqual(t["audit"]["true_suppressed_cells"], 0)

    def test_all_unavailable_row_retained(self):
        t = condition_tables(fixture(["Not Available"] * 2, ["2"] * 2), ["a", "b"])
        self.assertEqual(len(t["counts"]), 1)
        self.assertTrue(t["pct"].isna().all(axis=None))

    def test_missing_group_not_silently_omitted(self):
        t = condition_tables(fixture(["100"], groups=["a"]), ["a", "b"])
        self.assertTrue(t["model_pct"].isna().all(axis=None))

    def test_unknown_spinal_group_remains_unknown_after_merge(self):
        groups = ["all_other_conditions"] + legacy.SPINAL
        t = condition_tables(
            fixture(["100", "10", "Not Available"], ["-", "-", "2"], groups), groups
        )
        self.assertIn("spinal_cord_any", t["model_pct"])
        self.assertTrue(t["model_pct"].isna().all(axis=None))

    def test_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            condition_tables(fixture(["1", "2"], groups=["a", "a"]), ["a", "b"])

    def test_unknown_token_and_contradictory_note_rejected(self):
        for values, notes in [
            (["100", "Less than 11"], ["-", "2"]),
            (["100", "?"], ["-", "-"]),
            (["100", "5"], ["-", "1"]),
        ]:
            with self.assertRaises(ValueError):
                condition_tables(fixture(values, notes), ["a", "b"])

    def test_negative_fractional_infinite_count_rejected(self):
        for value in ["-1", "1.5", "inf"]:
            with self.assertRaises(ValueError):
                condition_tables(fixture(["100", value]), ["a", "b"])

    def test_zero_denominator_stays_undefined(self):
        t = condition_tables(fixture(["0", "0"]), ["a", "b"])
        self.assertTrue(t["model_pct"].isna().all(axis=None))

    def test_full_precision_small_positive_minutes(self):
        row = {"SMRY_CTGRY": "PROVIDER", "PRVDR_ID": "000001"}
        for g in ["PT", "OT", "SLP"]:
            row.update(
                {
                    f"TOT_{g}_MNTS": "1000",
                    f"INDVDL_{g}_MNTS": "1000",
                    f"CNCRNT_GRP_{g}_MNTS": "0",
                    f"COTRT_{g}_MNTS": "0",
                }
            )
        row["INDVDL_PT_MNTS"] = "999"
        row["CNCRNT_GRP_PT_MNTS"] = "1"
        t = minute_exposures(pd.DataFrame([row]))
        self.assertAlmostEqual(t.group10.iloc[0], 10 / 3000)
        self.assertGreater(t.group10.iloc[0], 0)
        self.assertEqual(round((t.group10.iloc[0] / 10), 3), 0)

    def test_invalid_minutes_not_silently_coerced(self):
        row = {"SMRY_CTGRY": "PROVIDER", "PRVDR_ID": "000001"}
        for g in ["PT", "OT", "SLP"]:
            for prefix in ["TOT", "INDVDL", "CNCRNT_GRP", "COTRT"]:
                row[f"{prefix}_{g}_MNTS"] = "*"
        row["TOT_PT_MNTS"] = "?"
        with self.assertRaises(ValueError):
            minute_exposures(pd.DataFrame([row]))

    def test_model_recovers_synthetic_truth(self):
        rng = np.random.default_rng(2026)
        s = pd.DataFrame(
            {
                "state": np.repeat(np.arange(20).astype(str), 10),
                "a": rng.normal(size=200),
                "b": rng.normal(size=200),
            }
        )
        s["y"] = 1 + 0.4 * s.a - 0.3 * s.b
        (tab, _, _), _, _ = checked_fit(s, "y", ["a", "b"])
        np.testing.assert_allclose(tab.loc[["a", "b"], "coef"], [0.4, -0.3], atol=1e-10)

    def test_nonfinite_or_rank_deficient_design_rejected(self):
        s = pd.DataFrame(
            {
                "state": ["A"] * 10 + ["B"] * 10,
                "a": np.arange(20, dtype=float),
                "y": np.arange(20, dtype=float),
            }
        )
        s.loc[0, "a"] = np.inf
        with self.assertRaises(ValueError):
            checked_fit(s, "y", ["a"])
        s["a"] = 0.0
        with self.assertRaises(ValueError):
            checked_fit(s, "y", ["a"])


if __name__ == "__main__":
    unittest.main()
