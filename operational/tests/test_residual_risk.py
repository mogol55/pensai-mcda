"""Regression tests for the declared, non-compensable residual-risk rule."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from pensai.core import decide
from pensai.service import process
from pensai.rust_check import scoring_request
from pensai_app.scoring import InputError

ROOT = Path(__file__).resolve().parents[1]
def fixture():
    return json.loads((ROOT / "examples/acquisto.json").read_text())

class ResidualRiskTests(unittest.TestCase):
    def test_zero_refused_before_scoring_or_audit_even_if_excluded(self):
        for value in (0, 0.0, -0.0):
            for excluded in (False, True):
                with self.subTest(value=value, excluded=excluded), tempfile.TemporaryDirectory() as d:
                    r = fixture()
                    r["alternatives"][0]["risk_level"] = value
                    if excluded:
                        r["alternatives"][0]["gates"]["safety"] = "FAIL"
                    journal = Path(d) / "audit.sqlite3"
                    with self.assertRaises(InputError) as err:
                        process(r, journal)
                    self.assertEqual(err.exception.as_dict()["code"], "zero_residual_risk_forbidden")
                    self.assertFalse(journal.exists())

    def test_small_positive_is_not_rounded_to_zero(self):
        r = fixture()
        r["alternatives"][1]["risk_level"] = 1e-12
        out = decide(r)
        self.assertEqual(out["via_unica"]["option_id"], "B")
        self.assertEqual(out["via_unica"]["risk_level"], 1e-12)
        self.assertFalse(out["metadata"]["execution_authorized"])

    def test_unknown_residual_risk_is_not_zero_or_admitted(self):
        r = fixture()
        for a in r["alternatives"]:
            a["risk_level"] = None
        result = decide(r)
        self.assertEqual(result["via_unica"]["status"], "ASTENSIONE")
        self.assertEqual(result["options_eligible"], [])
        self.assertTrue(all(o["risk_level"] is None for o in result["options"]))

    def test_gate_noncompensable_even_with_low_risk_and_perfect_ratings(self):
        for state in ("FAIL", "UNKNOWN"):
            r = fixture()
            b = r["alternatives"][1]
            b.update(risk_level=1e-12, values={"quality": 1, "price": 0})
            b["gates"]["risk_minimization"] = state
            out = decide(r)
            self.assertEqual(out["via_unica"]["option_id"], "A")
            excluded = next(o for o in out["options"] if o["id"] == "B")
            self.assertFalse(excluded["eligible"])
            self.assertIsNone(excluded["score"])
            self.assertIn("risk_minimization: " + state, excluded["exclusion_reasons"])
            self.assertEqual([a["id"] for a in scoring_request(r, out)["alternatives"]], ["A"])

    def test_gate_required_legacy_cannot_be_promoted_implicitly(self):
        r = fixture()
        del r["alternatives"][0]["gates"]["risk_minimization"]
        with self.assertRaises(InputError):
            decide(r)

    def test_no_minimized_alternative_abstains(self):
        r = fixture()
        for a in r["alternatives"]:
            a["gates"]["risk_minimization"] = "UNKNOWN"
        self.assertEqual(decide(r)["via_unica"]["status"], "ASTENSIONE")

    def test_old_review_threshold_and_no_risk_tiebreak(self):
        r = fixture()
        r["alternatives"][1]["risk_level"] = .71
        self.assertIn("RISK_GT_0_7", decide(r)["via_unica"]["review_triggers"])
        r["alternatives"][1]["values"] = copy.deepcopy(r["alternatives"][0]["values"])
        r["alternatives"][1]["risk_level"] = .001
        self.assertEqual(decide(r)["via_unica"]["status"], "ASTENSIONE")

    def test_schema_refuses_zero_and_missing_gate(self):
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema non installato")
        req_schema = json.loads((ROOT / "contract/request.schema.json").read_text())
        response_schema = json.loads((ROOT / "contract/response.schema.json").read_text())
        validator = jsonschema.Draft202012Validator(req_schema)
        validator.validate(fixture())
        r = fixture(); r["alternatives"][0]["risk_level"] = 0
        self.assertFalse(validator.is_valid(r))
        r = fixture(); del r["alternatives"][0]["gates"]["risk_minimization"]
        self.assertFalse(validator.is_valid(r))
        r = fixture(); r["alternatives"][0]["risk_level"] = None
        self.assertTrue(validator.is_valid(r))
        with tempfile.TemporaryDirectory() as d:
            out = process(fixture(), Path(d) / "audit.sqlite3")
            jsonschema.validate(out, response_schema)
            out["via_unica"]["risk_level"] = 0
            self.assertFalse(jsonschema.Draft202012Validator(response_schema).is_valid(out))

if __name__ == "__main__":
    unittest.main()
