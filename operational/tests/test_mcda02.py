import copy
import http.client
import itertools
import json
import math
import random
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer

from pensai_app.scoring import InputError, evaluate, validate, audit_summary
from pensai_app.mcda import rank
from pensai_app.ensemble import robust_rank
from pensai_app.real_decision import real_decision
from pensai_app.governance_bridge import evaluate_after_gates

ROOT = Path(__file__).resolve().parents[1]
def fixture():
    return json.loads((ROOT / "examples/calcolo.json").read_text())
def scores(result):
    return {r["id"]: r["score"] for r in result["ranking"]}


class CommonCases(unittest.TestCase):
    def test_language_independent_cases(self):
        for case in json.loads((ROOT / "tests/cases.json").read_text()):
            with self.subTest(case=case["id"]):
                for call in (rank, robust_rank):
                    if "error" in case:
                        with self.assertRaises(InputError) as cm:
                            call(case["request"])
                        self.assertEqual(cm.exception.code, case["error"])
                    else:
                        result = call(case["request"])
                        for key, value in case["expected"].items():
                            if key == "scores":
                                self.assertEqual(scores(result).keys(), value.keys())
                                for aid, target in value.items():
                                    self.assertAlmostEqual(scores(result)[aid], target, places=12)
                            else:
                                self.assertEqual(result[key], value)


class ValidationTests(unittest.TestCase):
    def check_error(self, req, code):
        with self.assertRaises(InputError) as cm:
            evaluate(req)
        self.assertEqual(cm.exception.code, code)

    def test_nonfinite_values(self):
        for v in (float("nan"), float("inf"), -float("inf"), 10**400):
            with self.subTest(v=repr(v)):
                r = fixture(); r["alternatives"][0]["values"]["quality"] = v
                self.check_error(r, "non_finite_number")
    def test_nonfinite_weights(self):
        for v in (float("nan"), float("inf"), -float("inf")):
            r = fixture(); r["policy"]["criteria"][0]["weight"] = v
            self.check_error(r, "non_finite_number")
    def test_nonfinite_policy(self):
        r = fixture(); r["policy"]["minimum_score"] = float("nan")
        self.check_error(r, "non_finite_number")
        r = fixture(); r["policy"]["criteria"][1]["scale"]["max"] = float("inf")
        self.check_error(r, "non_finite_number")
    def test_duplicate_raw_keys(self):
        for raw in ('{"version":"a","version":"b"}','{"nested":{"x":1,"x":2}}'):
            self.check_error(raw, "duplicate_json_key")
    def test_duplicate_value_keys(self):
        raw = json.dumps(fixture()).replace('"quality": 1,', '"quality": 1, "quality": 0.9,')
        self.check_error(raw, "duplicate_json_key")
    def test_raw_constants(self):
        for constant in ("NaN","Infinity","-Infinity"):
            self.check_error('{"x":'+constant+'}', "non_finite_number")
        raw = json.dumps(fixture()).replace('"quality": 1,','"quality": 1e999,')
        self.check_error(raw, "non_finite_number")
    def test_invalid_unicode(self):
        r = fixture(); r["alternatives"][0]["name"] = "\ud800"
        self.check_error(r, "invalid_utf8")
        self.check_error(json.dumps(r), "invalid_utf8")
        self.check_error(b'\xff', "invalid_json")
    def test_boolean_not_numeric(self):
        r = fixture(); r["alternatives"][0]["values"]["quality"] = True
        self.check_error(r, "expected_number")
    def test_numeric_string_not_numeric(self):
        r = fixture(); r["alternatives"][0]["values"]["quality"] = "0.5"
        self.check_error(r, "expected_number")
    def test_nested_malformed(self):
        r = fixture(); r["policy"]["criteria"][0]["scale"] = []
        self.check_error(r, "expected_object")
    def test_unknown_fields_cannot_bypass(self):
        r = fixture(); r["admitted_ids"] = ["A"]
        self.check_error(r, "unexpected_field")
    def test_invalid_version(self):
        r = fixture(); r["version"] = "pensai-mcda-0.1"
        self.check_error(r, "unsupported_version")
    def test_threshold_out_of_range(self):
        r = fixture(); r["policy"]["minimum_score"] = 1.1
        self.check_error(r, "out_of_range")
    def test_invalid_direction(self):
        r = fixture(); r["policy"]["criteria"][0]["direction"] = "ascending"
        self.check_error(r, "invalid_direction")
    def test_equal_scale_meaning(self):
        r = fixture(); s = r["policy"]["criteria"][0]["scale"]; s["meaning_max"] = s["meaning_min"]
        self.check_error(r, "indistinct_scale_endpoints")
    def test_payload_limit(self):
        self.check_error(b" " * 1000001, "payload_too_large")
    def test_no_criteria(self):
        r = fixture(); r["policy"]["criteria"] = []
        self.check_error(r, "empty_criteria")


class MathTests(unittest.TestCase):
    def test_permutation_invariance(self):
        r = fixture(); r["alternatives"].append({"id":"C","name":"C","values":{"price":20,"quality":0}})
        original = evaluate(r)
        for aa in itertools.permutations(r["alternatives"]):
            for cc in itertools.permutations(r["policy"]["criteria"]):
                q = copy.deepcopy(r); q["alternatives"] = list(aa); q["policy"]["criteria"] = list(cc)
                self.assertEqual(evaluate(q), original)
    def test_fixed_references_dominated_stability(self):
        r = fixture(); base = evaluate(r)
        r["alternatives"].append({"id":"C","name":"C","values":{"price":20,"quality":0}})
        with_c = evaluate(r)
        self.assertEqual(with_c["winner"], base["winner"])
        self.assertEqual([x for x in with_c["ranking"] if x["id"] != "C"], base["ranking"])
    def test_id_not_tiebreaker(self):
        r = fixture(); r["alternatives"][1]["values"] = r["alternatives"][0]["values"].copy()
        out = evaluate(r)
        self.assertIsNone(out["winner"]); self.assertEqual(out["status"], "tie")
    def test_near_tie(self):
        r = fixture(); r["alternatives"][1]["values"] = {"quality":1-1e-10,"price":20}
        self.assertEqual(evaluate(r)["status"], "tie")
    def test_threshold_precedes_tie(self):
        r = fixture(); r["policy"]["minimum_score"] = 1
        r["alternatives"][1]["values"] = r["alternatives"][0]["values"].copy()
        out = evaluate(r)
        self.assertEqual(out["status"], "abstention"); self.assertEqual(out["reason"],"below_minimum_score")
        self.assertEqual(out["tied_ids"],["A","B"])
    def test_threshold_inclusive(self):
        r = fixture(); r["policy"]["minimum_score"] = max(scores(evaluate(r)).values())
        self.assertEqual(evaluate(r)["status"], "candidate")
    def test_single_concordance_not_applicable(self):
        r = fixture(); r["alternatives"] = r["alternatives"][:1]
        self.assertIsNone(evaluate(r)["concordance"])
    def test_zero_weight_criterion(self):
        r = fixture(); r["policy"]["criteria"][0]["weight"] = 0
        self.assertAlmostEqual(scores(evaluate(r))["A"], .6)
        self.assertAlmostEqual(scores(evaluate(r))["B"], .8)
    def test_extreme_finite_scale(self):
        r = fixture(); c = r["policy"]["criteria"][1]
        c["scale"].update(min=-1e308,max=1e308)
        r["alternatives"][0]["values"]["price"] = 0
        self.assertAlmostEqual(scores(evaluate(r))["A"],.8)
    def test_extreme_finite_weights(self):
        r = fixture()
        for c in r["policy"]["criteria"]:c["weight"]=1e308
        self.assertAlmostEqual(scores(evaluate(r))["A"], .8)
    def test_policy_digest_changes(self):
        r = fixture(); h=evaluate(r)["policy_sha256"]
        r["policy"]["minimum_score"]=.7
        self.assertNotEqual(evaluate(r)["policy_sha256"],h)
    def test_weight_order_canonical_digest(self):
        r=fixture(); h=evaluate(r)["policy_sha256"]; r["policy"]["criteria"].reverse()
        self.assertEqual(evaluate(r)["policy_sha256"],h)
    def test_random_invariants(self):
        rng=random.Random(778)
        for _ in range(100):
            r=fixture()
            for a in r["alternatives"]:
                a["values"].update(quality=rng.random(),price=rng.random()*50)
            for c in r["policy"]["criteria"]:c["weight"]=rng.random()
            out=evaluate(r)
            for row in out["ranking"]:
                self.assertTrue(0 <= row["score"] <= 1)
                self.assertTrue(0 <= row["topsis"] <= 1)
                self.assertAlmostEqual(math.fsum(d["contribution"] for d in row["details"]),row["score"],places=14)
            r["alternatives"].reverse();r["policy"]["criteria"].reverse()
            self.assertEqual(evaluate(r),out)
    def test_topsis_cannot_decide(self):
        rng=random.Random(19)
        found=False
        for _ in range(500):
            r=fixture();r["policy"]["minimum_score"]=0
            for a in r["alternatives"]:a["values"].update(quality=rng.random(),price=rng.random()*50)
            out=evaluate(r)
            if out["concordance"] is False:
                found=True
                self.assertEqual(out["winner"],out["ranking"][0]["id"])
                self.assertNotIn(out["winner"],out["topsis_top_ids"])
                break
        self.assertTrue(found,"Test must exercise genuine discordance")


class IntegrationTests(unittest.TestCase):
    def test_same_kernel(self):
        req=fixture()
        self.assertEqual(rank(req),robust_rank(req))
    def test_legacy_gate_boundary(self):
        r=fixture();out,summary=evaluate_after_gates(r,["A"])
        self.assertEqual(out["winner"],"A")
        self.assertEqual(set(scores(out)),{"A"})
        self.assertEqual(out["governance"],"not_evaluated")
        self.assertEqual(summary,audit_summary(out))
    def test_gate_empty(self):
        out,_=evaluate_after_gates(fixture(),[])
        self.assertEqual(out["reason"],"no_admissible_alternatives")
    def test_gate_not_supplied(self):
        with self.assertRaises(ValueError):evaluate_after_gates(fixture(),None)
    def test_gate_unknown_id(self):
        with self.assertRaises(InputError):evaluate_after_gates(fixture(),["X"])
    def test_gate_duplicate_id(self):
        with self.assertRaises(InputError):evaluate_after_gates(fixture(),["A","A"])
    def test_summary_excludes_personal_text(self):
        r=fixture();r["alternatives"][0].update(name="PERSONA_TEST_XYZ",source="FONTE_TEST_XYZ")
        _,projection=evaluate_after_gates(r,["A","B"])
        doc=json.dumps(projection)
        self.assertNotIn("PERSONA_TEST_XYZ",doc);self.assertNotIn("FONTE_TEST_XYZ",doc)
        self.assertNotIn("values",projection)
    def test_contract_schemas(self):
        try: import jsonschema
        except ImportError: self.skipTest("Controllo strutturale opzionale: jsonschema non installato")
        for p in (ROOT/"contract").glob("*.json"):
            jsonschema.Draft202012Validator.check_schema(json.loads(p.read_text()))
        req=fixture()
        jsonschema.validate(req,json.loads((ROOT/"contract/scoring-request.schema.json").read_text()))
        jsonschema.validate(evaluate(req),json.loads((ROOT/"contract/scoring-response.schema.json").read_text()))

if __name__=="__main__":
    unittest.main()
