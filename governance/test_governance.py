import copy,json,tempfile,unittest
from pathlib import Path
import governance as g
class Governance(unittest.TestCase):
 def setUp(self):
  self.c,self.p,self.r,self.h=g.resources();self.d=g.template(self.c,self.r,self.h)
 def check(self):return g.assess(self.d,self.c,self.r,self.h)
 def test_open(self):
  x=self.check();self.assertEqual(x["disposition_counts"]["OPEN"],36);self.assertEqual(len(x["risks"]),12);self.assertFalse(x["execution_authorized"]);self.assertEqual(x["legal_conformity"],"NOT_DETERMINED")
 def test_all_claimed_never_release(self):
  for x in self.d["claims"]:
   x.update(disposition="REVIEW_DECLARED",artifact_sha256="a"*64,review_role="ASSURANCE" if self.c[x["control_id"]]["role"]!="ASSURANCE" else "LEGAL",review_date="2026-12-31")
  self.d["classification"]="NON_HIGH_RISK_DECLARED";self.d["classification_ref"]="a"*64
  for r in self.d["risks"]:r.update(severity=2,likelihood=2,residual_severity=1,residual_likelihood=1,treatment="REVIEW_DECLARED",artifact_sha256="b"*64)
  x=self.check();self.assertEqual(x["disposition_counts"]["REVIEW_DECLARED"],36);self.assertFalse(x["execution_authorized"]);self.assertEqual(x["release_status"],"NO_AUTOMATED_RELEASE")
 def test_extra_authorization(self):
  self.d["execution_authorized"]=True
  with self.assertRaises(ValueError):self.check()
 def test_bad_manifest(self):
  self.d["register_sha256"]="0"*64
  with self.assertRaises(ValueError):self.check()
 def test_missing_control(self):
  self.d["claims"].pop()
  with self.assertRaises(ValueError):self.check()
 def test_duplicate_control(self):
  self.d["claims"][1]=copy.deepcopy(self.d["claims"][0])
  with self.assertRaises(ValueError):self.check()
 def test_fake_review(self):
  self.d["claims"][0]["disposition"]="REVIEW_DECLARED"
  with self.assertRaises(ValueError):self.check()
 def test_role_conflict(self):
  x=next(x for x in self.d["claims"] if self.c[x["control_id"]]["role"]=="LEGAL")
  x.update(disposition="REVIEW_DECLARED",artifact_sha256="a"*64,review_role="LEGAL",review_date="2026-12-31")
  with self.assertRaises(ValueError):self.check()
 def test_nonapplicable_wrong_role(self):
  self.d["claims"][0].update(disposition="NOT_APPLICABLE_DECLARED",artifact_sha256="a"*64,review_role="ASSURANCE",review_date="2026-12-31")
  with self.assertRaises(ValueError):self.check()
 def test_invalid_date(self):
  self.d["claims"][0].update(disposition="REVIEW_DECLARED",artifact_sha256="a"*64,review_role="ASSURANCE",review_date="2026-02-30")
  with self.assertRaises(ValueError):self.check()
 def test_class_without_reference(self):
  self.d["classification"]="NOT_AI_DECLARED"
  with self.assertRaises(ValueError):self.check()
 def test_incomplete_risk(self):
  self.d["risks"].pop()
  with self.assertRaises(ValueError):self.check()
 def test_invalid_risk(self):
  self.d["risks"][0].update(severity=True,likelihood=2,residual_severity=1,residual_likelihood=1,treatment="REVIEW_DECLARED",artifact_sha256="a"*64)
  with self.assertRaises(ValueError):self.check()
 def test_high_residual_escalates(self):
  self.d["risks"][0].update(severity=5,likelihood=4,residual_severity=4,residual_likelihood=1,treatment="REVIEW_DECLARED",artifact_sha256="a"*64)
  self.assertEqual(self.check()["risks"][0]["escalation"],"HUMAN_REVIEW_REQUIRED")
 def test_nonvalid_scope(self):
  self.d["scope"]="PRODUCTION"
  with self.assertRaises(ValueError):self.check()
 def test_duplicate_keys(self):
  with self.assertRaises(ValueError):g.parse(b'{"x":1,"x":2}')
 def test_nonfinite(self):
  with self.assertRaises(ValueError):g.parse(b'{"x":NaN}')
 def test_oversize(self):
  with self.assertRaises(ValueError):g.parse(b' '*250001)
 def test_no_overwrite(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"report.json";g.write_new(p,{"a":1})
   self.assertEqual(p.stat().st_mode&0o777,0o600)
   with self.assertRaises(FileExistsError):g.write_new(p,{"a":2})
   self.assertEqual(json.loads(p.read_bytes()),{"a":1})
 def test_evidence_consistency(self):
  self.assertEqual(len(self.p),17)
  self.assertTrue(all(set(c["evidence"])<=self.p.keys() for c in self.c.values()))
if __name__=="__main__":unittest.main()
