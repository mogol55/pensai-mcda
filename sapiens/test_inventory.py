import json,tempfile,unittest
from pathlib import Path
from inventory import scan
class InventoryTests(unittest.TestCase):
 def test_aggregate_and_no_secrets(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/"private-person.txt").write_text("private@example.org");(r/"code.py").write_text("print(1)");(r/"example.privateextension").write_text("x")
   out=scan(r);self.assertEqual(out["files"],3);self.assertEqual(out["text_candidates"],1)
   self.assertEqual(sum(v["count"] for v in out["extensions"]),3)
   self.assertNotIn("private-person",json.dumps(out));self.assertNotIn("example.org",json.dumps(out));self.assertNotIn("privateextension",json.dumps(out))
 def test_no_follow_symlink_or_backups(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/"a").mkdir();(r/"a"/"doc.md").write_text("ok");(r/"link").symlink_to(r/"a",target_is_directory=True);(r/"filelink").symlink_to(r/"a"/"doc.md");(r/"NON TOCCARE").mkdir();(r/"NON TOCCARE"/"secret.txt").write_text("x")
   out=scan(r);self.assertEqual(out["files"],1);self.assertEqual(out["skipped"],3)
 def test_invalid_root(self):
  with self.assertRaises(ValueError):scan("/does-not-exist-sapiens")
 def test_empty(self):
  with tempfile.TemporaryDirectory() as d:self.assertEqual(scan(d)["extensions"],[])
