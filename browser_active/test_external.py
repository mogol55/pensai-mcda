import tempfile,unittest
from pathlib import Path
from engine import NavError
from parserbox import collect_dom,login_forms,_dom_validate
from audit_dependencies import report_results
class IsolatedParsers(unittest.TestCase):
    def test_dom_sandbox(self):
        from domlab import evaluate
        m=collect_dom("<p id='p'>prima</p><script>document.getElementById('p').textContent='OK';</script>")
        self.assertIn("OK",[x["text"] for x in evaluate(m)["rows"]])
    def test_dom_bad_parent(self):
        with self.assertRaises(NavError):_dom_validate({"nodes":[{"tag":"body","attrs":{},"parent":0,"text":""}],"scripts":[],"omitted":0,"csp":False},"https://example.org/",False)
    def test_login_sandbox_policy_and_fields(self):
        raw="<form method='post'><input name='csrf' type='hidden' value='fixture'><input name='p' type='password'></form>"
        self.assertEqual(login_forms(raw,"https://example.org/")[0].fields,[("csrf","hidden","fixture"),("p","password","")])
        self.assertEqual(login_forms(raw,"https://example.org/","default-src 'none'"),[])
        self.assertEqual(login_forms(raw.replace("method='post'","method='post' action='https://other.org/'"),"https://example.org/"),[])
    def test_hidden_and_duplicate_forms_rejected(self):
        for raw in ("<div hidden><form method='post'><input name='p' type='password'></form></div>","<template><form method='post'><input name='p' type='password'></form></template>","<form method='post' method='get'><input name='p' type='password'></form>"):
            self.assertEqual(login_forms(raw,"https://example.org/"),[])
class AdvisoryResults(unittest.TestCase):
    def result(self,values):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"result.xml";p.write_text('<oval_results xmlns="http://oval.mitre.org/XMLSchema/oval-results-5"><results><system><definitions>'+''.join(f'<definition definition_id="oval:com.ubuntu:def:{i}" result="{v}"/>' for i,v in enumerate(values))+'</definitions></system></results></oval_results>')
            return report_results(p)
    def test_true(self):self.assertEqual(self.result(["true","false"])["status"],"FINDINGS_PRESENT")
    def test_unknown(self):self.assertEqual(self.result(["false","unknown"])["status"],"INCOMPLETE")
    def test_clean(self):self.assertEqual(self.result(["false","not applicable"])["status"],"NO_MATCHES_IN_FEED")
    def test_empty(self):
        with self.assertRaises(ValueError):self.result([])
