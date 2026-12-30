import os
import unittest
from unittest.mock import patch
from hf_demo.scenarios import synthetic_request, evaluate_synthetic
from pensai.core import decide
from pensai.rust_check import EngineVerificationError

class DemoScenarioTests(unittest.TestCase):
    def test_only_fixed_synthetic_cases(self):
        with self.assertRaises(ValueError):
            synthetic_request("un caso arbitrario")
        for label, status, option in (
            ("Esempio base","RACCOMANDAZIONE","B"),
            ("Veto sicurezza su B","RACCOMANDAZIONE","A"),
            ("Sicurezza ignota per tutte","ASTENSIONE",None),
            ("Parità","ASTENSIONE",None),
            ("Dato ignoto","ASTENSIONE",None),
            ("Rischio elevato","APPROVAZIONE_UMANA_RICHIESTA","B"),
        ):
            with self.subTest(label=label):
                r=decide(synthetic_request(label))
                self.assertEqual((r["via_unica"]["status"],r["via_unica"]["option_id"]),(status,option))
                self.assertFalse(r["metadata"]["execution_authorized"])

    def test_no_rust_no_demo_result(self):
        with patch.dict(os.environ, {"PENSAI_REQUIRE_RUST":"1","PENSAI_RUST_BIN":""}):
            with self.assertRaises(EngineVerificationError):
                evaluate_synthetic("Esempio base")

    @unittest.skipUnless(os.environ.get("PENSAI_RUST_BIN"),"richiede binario Rust compilato")
    def test_demo_real_bin(self):
        r=evaluate_synthetic("Veto sicurezza su B")
        self.assertEqual(r["result"]["metadata"]["rust_verification"],"MATCHED")
        self.assertEqual(r["result"]["via_unica"]["option_id"],"A")
        self.assertEqual(r["audit_retention"],"isolated_and_deleted_after_request")
