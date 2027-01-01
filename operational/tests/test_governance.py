"""Collaudo del primo motore adattato, audit e ingressi operativi."""
import copy
import hashlib
import http.client
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from pensai.core import decide, GATES
from pensai.service import process, decode
from pensai.audit import verify, AuditError, digest, GENESIS
from pensai.http import make_server
from pensai_app.real_decision import real_decision
from pensai_app.scoring import InputError, evaluate

ROOT=Path(__file__).resolve().parents[1]
def fixture():
    return json.loads((ROOT/"examples/acquisto.json").read_text())
def candidate(req):
    return decide(req)["via_unica"]

class GovernanceTests(unittest.TestCase):
    def test_original_sources_integrity(self):
        if not (ROOT/"legacy/SHA256SUMS").is_file():
            self.skipTest("sorgenti storici custoditi nella baseline congelata, non ridistribuiti")
        for line in (ROOT/"legacy/SHA256SUMS").read_text().splitlines():
            h,n=line.split("  ",1)
            self.assertEqual(hashlib.sha256((ROOT/"legacy"/n).read_bytes()).hexdigest(),h)
    def test_recommendation_formal_only(self):
        r=decide(fixture())
        self.assertEqual(r["via_unica"]["status"],"RACCOMANDAZIONE")
        self.assertEqual(r["via_unica"]["option_id"],"B")
        self.assertFalse(r["metadata"]["execution_authorized"])
        self.assertEqual(r["metadata"]["evidence_verification"],"DECLARED_ATTESTATIONS_ONLY")
    def test_each_gate_veto_cannot_compensate(self):
        for gate in GATES:
            for status in ("FAIL","UNKNOWN"):
                with self.subTest(gate=gate,status=status):
                    req=fixture();b=req["alternatives"][1];b["gates"][gate]=status
                    b["values"]={"quality":1,"price":0}
                    r=decide(req)
                    self.assertEqual(r["via_unica"]["option_id"],"A")
                    self.assertNotIn("B",r["options_eligible"])
                    self.assertIsNone(next(o for o in r["options"] if o["id"]=="B")["score"])
    def test_no_evidence(self):
        r=fixture();r["alternatives"][1]["evidence"]=[]
        self.assertEqual(candidate(r)["option_id"],"A")
    def test_self_attestation(self):
        r=fixture();r["alternatives"][1]["evidence"][0]["reviewer_id"]="proposer_demo"
        self.assertEqual(candidate(r)["option_id"],"A")
    def test_non_independent(self):
        r=fixture();r["alternatives"][1]["evidence"][0]["independent_attestation"]=False
        self.assertEqual(candidate(r)["option_id"],"A")
    def test_contradiction_and_unknown_veto(self):
        for outcome in ("CONTRADICTS","UNDETERMINED"):
            r=fixture();r["alternatives"][1]["evidence"].append({"source_id":"OTHER","reviewer_id":"REVIEWER_DEMO","outcome":outcome,"independent_attestation":True})
            self.assertEqual(candidate(r)["option_id"],"A")
    def test_all_excluded(self):
        r=fixture()
        for a in r["alternatives"]:a["gates"]["ethics"]="FAIL"
        out=decide(r);self.assertEqual(out["via_unica"]["status"],"ASTENSIONE")
        self.assertIsNone(out["via_unica"]["option_id"]);self.assertEqual(out["diagnostic"]["ranking"],[])
    def test_empty(self):
        r=fixture();r["alternatives"]=[]
        self.assertEqual(candidate(r)["status"],"ASTENSIONE")
    def test_unknown_rating_global_abstention(self):
        r=fixture();r["alternatives"][0]["values"]["quality"]=None
        out=decide(r);self.assertEqual(out["via_unica"]["review_triggers"],["UNKNOWN_RATING"])
        self.assertEqual(out["diagnostic"]["ranking"],[])
    def test_unknown_rating_excluded_gate_does_not_block(self):
        r=fixture();r["alternatives"][0]["values"]["quality"]=None;r["alternatives"][0]["gates"]["logic"]="FAIL"
        self.assertEqual(candidate(r)["option_id"],"B")
    def test_unknown_risk_and_confidence_excluded(self):
        for field in ("risk_level","confidence"):
            r=fixture();r["alternatives"][1][field]=None
            self.assertEqual(candidate(r)["option_id"],"A")
    def test_risk_review_preserved(self):
        r=fixture();r["alternatives"][1]["risk_level"]=.71
        v=candidate(r);self.assertEqual(v["status"],"APPROVAZIONE_UMANA_RICHIESTA");self.assertIn("RISK_GT_0_7",v["review_triggers"])
    def test_confidence_review_preserved(self):
        r=fixture();r["alternatives"][1]["confidence"]=.39
        self.assertIn("DECLARED_CONFIDENCE_LT_0_4",candidate(r)["review_triggers"])
    def test_critical_review_preserved(self):
        r=fixture();r["case"]["priority"]="CRITICAL"
        self.assertIn("PRIORITY_CRITICAL",candidate(r)["review_triggers"])
    def test_score_review_preserved_when_minimum_permits(self):
        r=fixture();r["policy"]["minimum_score"]=.1;r["alternatives"]=r["alternatives"][:1]
        r["alternatives"][0]["values"]={"quality":.2,"price":40}
        self.assertIn("SCORE_LT_0_4",candidate(r)["review_triggers"])
    def test_threshold_abstention(self):
        r=fixture();r["policy"]["minimum_score"]=.9
        self.assertEqual(candidate(r)["review_triggers"],["BELOW_MINIMUM_SCORE"])
    def test_tie_no_risk_or_id_fallback(self):
        r=fixture();r["alternatives"][1]["values"]=r["alternatives"][0]["values"].copy()
        r["alternatives"][1]["risk_level"]=0.01
        out=decide(r);self.assertEqual(out["via_unica"]["status"],"ASTENSIONE")
        self.assertIsNone(out["via_unica"]["option_id"]);self.assertEqual(out["diagnostic"]["tied_ids"],["A","B"])
    def test_determinism_excluding_event_metadata(self):
        r=fixture();a=decide(r)
        r["alternatives"].reverse();r["policy"]["criteria"].reverse()
        b=decide(r)
        for out in (a,b):
            out["metadata"].pop("timestamp");out["metadata"].pop("request_id")
        self.assertEqual(a,b)
    def test_dominated_addition_stability(self):
        r=fixture();a=decide(r)
        c=copy.deepcopy(r["alternatives"][0]);c.update(id="C",name="C",values={"quality":0,"price":50});r["alternatives"].append(c)
        b=decide(r);self.assertEqual(a["via_unica"],b["via_unica"])
        self.assertEqual(a["diagnostic"]["ranking"],[x for x in b["diagnostic"]["ranking"] if x["id"]!="C"])
    def test_scoring_single_authority(self):
        r=fixture();d=decide(r)["diagnostic"]
        pure=evaluate({"version":r["version"],"policy":r["policy"],"alternatives":[{k:a[k] for k in ("id","name","values")} for a in r["alternatives"]]})
        self.assertEqual(d["ranking"],pure["ranking"])
    def test_invalid_excluded_still_rejected(self):
        r=fixture();r["alternatives"][0]["gates"]["logic"]="FAIL";r["alternatives"][0]["values"]["quality"]=float("nan")
        with self.assertRaises(InputError):decide(r)
    def test_invalid_governance_input(self):
        for fn in (lambda r:r["case"].update(deadline="2026-02-31"),lambda r:r["alternatives"][0].update(risk_level=float("inf")),lambda r:r["alternatives"][0].update(confidence=True),lambda r:r["alternatives"][0]["gates"].pop("ethics"),lambda r:r["case"].update(title="\ud800"),lambda r:r.update(admitted_ids=["B"]),lambda r:r["alternatives"][0]["evidence"][0].update(independent_attestation="true")):
            r=fixture();fn(r)
            with self.assertRaises(InputError):decide(r)
    def test_duplicate_evidence_casefold(self):
        r=fixture();r["alternatives"][0]["evidence"].append({"source_id":"source_a","reviewer_id":"REVIEWER_DEMO","outcome":"SUPPORTS","independent_attestation":True})
        with self.assertRaises(InputError):decide(r)
    def test_policy_digest_changes(self):
        r=fixture();h=decide(r)["metadata"]["policy_sha256"];r["policy"]["minimum_score"]=.6
        self.assertNotEqual(decide(r)["metadata"]["policy_sha256"],h)

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=ROOT.parent);self.path=Path(self.temp.name)/"audit.sqlite3"
    def tearDown(self):self.temp.cleanup()
    def test_transaction_chain_and_anchor(self):
        a=process(fixture(),self.path)["metadata"]["audit"];b=process(fixture(),self.path)["metadata"]["audit"]
        self.assertEqual(a["sequence"],1);self.assertEqual(b["sequence"],2)
        self.assertEqual(verify(self.path,b["head"])["events"],2)
        with self.assertRaises(AuditError):verify(self.path,a["head"])
    def test_no_texts_and_policy_trace(self):
        r=fixture();r["case"]["title"]="PERSONAL_TITLE_XYZ";r["case"]["objective"]="PERSONAL_OBJECTIVE_XYZ"
        r["alternatives"][0]["name"]="PERSONAL_NAME_XYZ";r["alternatives"][0]["source"]="PERSONAL_SOURCE_XYZ"
        out=process(r,self.path)
        with sqlite3.connect(self.path) as con:
            payload=con.execute("SELECT payload FROM events").fetchone()[0]
        self.assertNotIn("PERSONAL_",payload);self.assertNotIn("REVIEWER_DEMO",payload)
        event=json.loads(payload)
        self.assertEqual(event["policy_sha256"],out["metadata"]["policy_sha256"])
        self.assertEqual(event["policy_version"],r["policy"]["version"])
        self.assertEqual(event["scoring_policy_sha256"],out["metadata"]["scoring_policy_sha256"])
        self.assertEqual(os.stat(self.path).st_mode & 0o777,0o600)
    def test_tamper_detected_fail_closed(self):
        process(fixture(),self.path)
        with sqlite3.connect(self.path) as c:c.execute("UPDATE events SET payload='tampered' WHERE seq=1")
        with self.assertRaises(AuditError):verify(self.path)
        with self.assertRaises(AuditError):process(fixture(),self.path)
    def test_truncation_detected_with_external_head(self):
        process(fixture(),self.path);result=process(fixture(),self.path)
        with sqlite3.connect(self.path) as c:c.execute("DELETE FROM events WHERE seq=2")
        self.assertTrue(verify(self.path)["valid"])
        with self.assertRaises(AuditError):verify(self.path,result["metadata"]["audit"]["head"])
    def test_full_rewrite_detected_only_with_external_head(self):
        out=process(fixture(),self.path);original=out["metadata"]["audit"]["head"]
        with sqlite3.connect(self.path) as c:
            payload='{"rewritten":true}'
            c.execute("UPDATE events SET payload=?,hash=? WHERE seq=1",(payload,digest(GENESIS,payload)))
        self.assertTrue(verify(self.path)["valid"])
        with self.assertRaises(AuditError):verify(self.path,original)
    def test_audit_failure_never_returns_result(self):
        with patch("pensai.service.append",side_effect=sqlite3.OperationalError("simulated")):
            with self.assertRaises(AuditError):process(fixture(),self.path)
    def test_bad_path_fail_closed(self):
        with self.assertRaises(AuditError):process(fixture(),self.path/"not_possible.sqlite3")
    def test_missing_verify_no_creation(self):
        with self.assertRaises(AuditError):verify(self.path)
        self.assertFalse(self.path.exists())
    def test_invalid_db(self):
        self.path.write_bytes(b"not sqlite")
        with self.assertRaises(AuditError):verify(self.path)
        with self.assertRaises(AuditError):process(fixture(),self.path)
    def test_invalid_input_no_event(self):
        r=fixture();r["case"].pop("title")
        with self.assertRaises(InputError):process(r,self.path)
        self.assertFalse(self.path.exists())
    def test_concurrent_append(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            outs=list(pool.map(lambda _:process(fixture(),self.path),range(16)))
        self.assertEqual(sorted(o["metadata"]["audit"]["sequence"] for o in outs),list(range(1,17)))
        self.assertEqual(verify(self.path)["events"],16)
    def test_entry_points_same_service(self):
        result=real_decision(fixture(),self.path)
        self.assertEqual(result["via_unica"],decide(fixture())["via_unica"])
        self.assertEqual(verify(self.path)["events"],1)
    def test_cli_and_verify(self):
        cmd=[sys.executable,"-m","pensai","--audit",str(self.path)]
        p=subprocess.run(cmd+["decide","examples/acquisto.json"],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr);out=json.loads(p.stdout)
        q=subprocess.run(cmd+["audit-verify","--expected-head",out["metadata"]["audit"]["head"]],cwd=ROOT,capture_output=True,text=True)
        self.assertEqual(q.returncode,0,q.stderr);self.assertTrue(json.loads(q.stdout)["valid"])
    def test_cli_bad_input(self):
        p=subprocess.run([sys.executable,"-m","pensai","--audit",str(self.path),"decide","-"],cwd=ROOT,input='{"x":NaN}',capture_output=True,text=True)
        self.assertEqual(p.returncode,2);self.assertEqual(json.loads(p.stderr)["code"],"non_finite_number")
    def test_governed_contract(self):
        try: import jsonschema
        except ImportError: self.skipTest("jsonschema non installato")
        r=fixture()
        jsonschema.validate(r,json.loads((ROOT/"contract/request.schema.json").read_text()))
        for mode in ("recommendation","tie","unknown","review","excluded"):
            x=copy.deepcopy(r)
            if mode=="tie":x["alternatives"][1]["values"]=x["alternatives"][0]["values"].copy()
            if mode=="unknown":x["alternatives"][0]["values"]["quality"]=None
            if mode=="review":x["case"]["priority"]="CRITICAL"
            if mode=="excluded":x["alternatives"][0]["gates"]["logic"]="FAIL"
            jsonschema.validate(process(x,self.path),json.loads((ROOT/"contract/response.schema.json").read_text()))

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=ROOT.parent);self.path=Path(self.temp.name)/"audit.sqlite3"
        self.server=make_server("127.0.0.1",0,self.path);self.port=self.server.server_port
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def call(self,method,path,body=None,headers=None):
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=5)
        try:
            c.request(method,path,body=body,headers=headers or {})
            r=c.getresponse();return r.status,r.read()
        finally:c.close()
    def post(self,path="/v2/decisions",body=None,origin=None):
        return self.call("POST",path,body if body is not None else json.dumps(fixture()),{"Origin":origin or f"http://127.0.0.1:{self.port}","Content-Type":"application/json"})
    def test_ui_served_safe_text(self):
        status,body=self.call("GET","/")
        self.assertEqual(status,200);self.assertIn(b"Supporto decisionale formale",body);self.assertNotIn(b"innerHTML",body)
    def test_api_matches_core_and_audit(self):
        status,raw=self.post()
        self.assertEqual(status,200);out=json.loads(raw)
        self.assertEqual(out["via_unica"],decide(fixture())["via_unica"])
        self.assertEqual(verify(self.path)["events"],1)
    def test_alias_same_service(self):
        a,raw=self.post();b,raw2=self.post("/api/evaluate")
        self.assertEqual((a,b),(200,200));self.assertEqual(json.loads(raw)["via_unica"],json.loads(raw2)["via_unica"])
        self.assertEqual(verify(self.path)["events"],2)
    def test_old_ungoverned_input_rejected(self):
        status,raw=self.post(body=(ROOT/"examples/calcolo.json").read_text())
        self.assertEqual(status,400);self.assertFalse(self.path.exists())
    def test_cross_origin_denied(self):
        status,_=self.post(origin="https://example.invalid")
        self.assertEqual(status,403);self.assertFalse(self.path.exists())
    def test_untrusted_host_denied(self):
        status,_=self.call("GET","/",headers={"Host":"example.invalid"})
        self.assertEqual(status,403)
    def test_bad_json_controlled(self):
        status,body=self.post(body='{"x":NaN}')
        self.assertEqual(status,400);self.assertEqual(json.loads(body)["code"],"non_finite_number")
    def test_tampered_audit_http_503(self):
        self.post()
        with sqlite3.connect(self.path) as c:c.execute("UPDATE events SET hash='bad'")
        status,raw=self.post()
        self.assertEqual(status,503);self.assertEqual(json.loads(raw)["error"],"AUDIT_UNAVAILABLE")
    def test_verify_http(self):
        self.post();status,body=self.call("GET","/v2/audit/verify")
        self.assertEqual(status,200);self.assertEqual(json.loads(body)["events"],1)
    def test_remote_binding_denied(self):
        with self.assertRaises(ValueError):make_server("0.0.0.0",0,self.path)
