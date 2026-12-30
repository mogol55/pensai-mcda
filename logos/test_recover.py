import hashlib,json,unittest
from recover import extract
class Recovery(unittest.TestCase):
 def make(self,common,compressed):
  raw=("const COMMON = "+json.dumps(common)+"; const compressed = "+json.dumps(compressed)+";").encode()
  return raw,hashlib.sha256(raw).hexdigest()
 def test_literal_separator_and_dedup(self):
  raw,h=self.make(["Albero","albero","città","<x>"],"prova\\nscelta\\nalbero\\na@b.it")
  p,r=extract(raw,h)
  self.assertEqual(p["forms"],["albero","città","prova","scelta"]);self.assertEqual(r,{"unique":6,"excluded":2,"recovered":4})
 def test_mismatch_and_bounds(self):
  raw,h=self.make(["a"],"b")
  with self.assertRaises(ValueError):extract(raw,"0"*64)
  with self.assertRaises(ValueError):extract(b"x"*2000001,hashlib.sha256(b"x"*2000001).hexdigest())
 def test_no_execution_and_ambiguous(self):
  for raw in [b"const COMMON = alert(1); const compressed = \"b\";",b"const COMMON = []; const COMMON = []; const compressed = \"b\";"]:
   with self.assertRaises(ValueError):extract(raw,hashlib.sha256(raw).hexdigest())
