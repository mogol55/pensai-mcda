"""Release gates for the local bridge (mocked boundaries plus real binary on CI)."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from pensai.core import decide
from pensai.rust_check import EngineVerificationError, scoring_request, verify_rust
from pensai.service import process
from pensai.audit import verify
from pensai_app.scoring import InputError, evaluate

ROOT = Path(__file__).resolve().parents[1]
def fixture():
    return json.loads((ROOT / "examples/acquisto.json").read_text())

class SafetyTests(unittest.TestCase):
    def test_safety_veto_even_perfect_ratings(self):
        for state in ("FAIL", "UNKNOWN"):
            r = fixture()
            r["alternatives"][1]["gates"]["safety"] = state
            r["alternatives"][1]["values"] = {"quality": 1, "price": 0}
            result = decide(r)
            self.assertEqual(result["via_unica"]["option_id"], "A")
            excluded = next(o for o in result["options"] if o["id"] == "B")
            self.assertIsNone(excluded["score"])
            self.assertIn("safety: " + state, excluded["exclusion_reasons"])
            self.assertFalse(result["metadata"]["execution_authorized"])

    def test_missing_safety_rejected(self):
        r = fixture()
        del r["alternatives"][0]["gates"]["safety"]
        with self.assertRaises(InputError):
            decide(r)

    def test_no_safe_alternative_abstains(self):
        r = fixture()
        for a in r["alternatives"]:
            a["gates"]["safety"] = "FAIL"
        self.assertEqual(decide(r)["via_unica"]["status"], "ASTENSIONE")

class BridgeBoundaryTests(unittest.TestCase):
    def test_filter_before_scoring_and_preserve_unknown_rating(self):
        r = fixture()
        r["alternatives"][0]["gates"]["safety"] = "FAIL"
        r["alternatives"][1]["values"]["quality"] = None
        result = decide(r)
        self.assertEqual(result["diagnostic"]["reason"], "unknown_value")
        projected = scoring_request(r,result)
        self.assertEqual([a["id"] for a in projected["alternatives"]], ["B"])
        self.assertIsNone(projected["alternatives"][0]["values"]["quality"])

    def test_required_missing_binary_no_audit(self):
        with tempfile.TemporaryDirectory() as d:
            audit = Path(d)/"audit.sqlite3"
            with patch.dict(os.environ, {"PENSAI_REQUIRE_RUST":"1","PENSAI_RUST_BIN":""}):
                with self.assertRaises(EngineVerificationError):
                    process(fixture(),audit)
            self.assertFalse(audit.exists())

    def test_subprocess_failure_no_audit(self):
        with tempfile.TemporaryDirectory() as d:
            audit = Path(d)/"audit.sqlite3"
            with patch.dict(os.environ, {"PENSAI_REQUIRE_RUST":"1","PENSAI_RUST_BIN":str(ROOT/"README.md")}):
                with patch("pensai.rust_check.subprocess.run", side_effect=OSError):
                    with self.assertRaises(EngineVerificationError):
                        process(fixture(),audit)
            self.assertFalse(audit.exists())

    def test_mock_match_and_corrupt_result(self):
        r = fixture()
        result = decide(r)
        diagnostic = evaluate(scoring_request(r,result))
        envelope = {"authorization":False,"recommendation":None,
                    "decision_status":"abstention","decision_reason":"original_governance_not_integrated",
                    "diagnostic":diagnostic}
        with tempfile.TemporaryDirectory() as d:
            audit = Path(d)/"audit.sqlite3"
            with patch.dict(os.environ, {"PENSAI_REQUIRE_RUST":"1","PENSAI_RUST_BIN":str(ROOT/"README.md")}):
                with patch("pensai.rust_check.subprocess.run") as run:
                    run.return_value.stdout = json.dumps(envelope).encode()
                    out = process(r,audit)
                    self.assertEqual(out["metadata"]["rust_verification"], "MATCHED")
                    self.assertEqual(verify(audit)["events"], 1)
                    envelope["diagnostic"]["winner"] = "A"
                    run.return_value.stdout = json.dumps(envelope).encode()
                    with self.assertRaises(EngineVerificationError):
                        process(r,audit)
                    self.assertEqual(verify(audit)["events"], 1)
                    envelope["diagnostic"]["winner"] = "B"
                    envelope["authorization"] = True
                    run.return_value.stdout = json.dumps(envelope).encode()
                    with self.assertRaises(EngineVerificationError):
                        process(r,audit)
                    self.assertEqual(verify(audit)["events"], 1)

@unittest.skipUnless(os.environ.get("PENSAI_RUST_BIN"),"richiede binario Rust compilato")
class RealRustIntegration(unittest.TestCase):
    def test_real_rust_normal_tie_veto_unknown_review_and_empty(self):
        for mode in ("normal","tie","veto","unknown","review","empty","all_excluded","threshold","risk_not_minimized","risk_unknown"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d:
                r = fixture()
                if mode=="tie": r["alternatives"][1]["values"]=copy.deepcopy(r["alternatives"][0]["values"])
                if mode=="veto": r["alternatives"][1]["gates"]["safety"]="FAIL"
                if mode=="unknown": r["alternatives"][0]["values"]["quality"]=None
                if mode=="review": r["alternatives"][1]["risk_level"]=0.9
                if mode=="empty": r["alternatives"]=[]
                if mode=="all_excluded":
                    for a in r["alternatives"]:a["gates"]["safety"]="UNKNOWN"
                if mode=="threshold":r["policy"]["minimum_score"]=1
                if mode=="risk_not_minimized":r["alternatives"][1]["gates"]["risk_minimization"]="FAIL"
                if mode=="risk_unknown":
                    for a in r["alternatives"]:a["risk_level"]=None
                audit = Path(d)/"audit.sqlite3"
                out = process(r,audit)
                self.assertEqual(out["metadata"]["rust_verification"],"MATCHED")
                self.assertFalse(out["metadata"]["execution_authorized"])
                self.assertEqual(out["via_unica"],decide(r)["via_unica"])
                self.assertEqual(verify(audit)["events"],1)
