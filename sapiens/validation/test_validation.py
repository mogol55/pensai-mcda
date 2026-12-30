import hashlib,json,tempfile,unittest
from pathlib import Path
from scan import scan,inspect_bytes,LIMIT
from verify_manifest import verify
from verify_sources import check
def sha(b):return hashlib.sha256(b).hexdigest()
class Triage(unittest.TestCase):
 def test_hash_no_claim(self):
  r=inspect_bytes(b"synthetic note", ".md")
  self.assertEqual(r["status"],"EDITORIAL_REVIEW_REQUIRED");self.assertEqual(r["sha256"],sha(b"synthetic note"))
 def test_sensitive_quarantine(self):
  for b in [b"private@example.org",b"password=abcdef",b"<script>bad</script>",b"\x00",b"\xff",b"RSSMRA80A01H501U"]:
   self.assertEqual(inspect_bytes(b,".txt")["status"],"QUARANTINE")
 def test_invalid_json(self):
  for b in [b'{"x":1,"x":2}',b'{"x":NaN}',b'{']:
   self.assertIn("json_invalid",inspect_bytes(b,".json")["flags"])
 def test_aggregate_duplicates_no_names(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/"private.txt").write_text("hello");(r/"copy.md").write_text("hello");(r/"archive.zip").write_bytes(b"hello");(r/"x").symlink_to(r/"private.txt");(r/"big.txt").write_bytes(b"x"*(LIMIT+1));(r/"NON TOCCARE").mkdir()
   out=scan(r);self.assertEqual(out["files"],4);self.assertEqual(out["duplicate_text_copies"],1);self.assertEqual(out["statuses"]["METADATA_ONLY"],1);self.assertEqual(out["statuses"]["SIZE_LIMIT_REVIEW"],1);self.assertEqual(out["skipped"],2);self.assertEqual(out["validated_knowledge"],0);self.assertNotIn("private",json.dumps(out))
 def test_manifest_states(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);a=r/"archive";a.mkdir();(a/"ok.txt").write_bytes(b"abc");(a/"bad.txt").write_bytes(b"zzz");(a/"size.txt").write_bytes(b"x");(a/"link").symlink_to(a/"ok.txt")
   def rec(p):return {"path":p,"suffix":".txt","size":3,"sha256":sha(b"abc")}
   rows=[rec(x) for x in ["ok.txt","bad.txt","size.txt","missing.txt","../outside","link","ok.txt"]];f=r/"m.json";f.write_text(json.dumps({"document_count":len(rows),"documents":rows}))
   out=verify(f,a);self.assertEqual(out["statuses"],{"HASH_MATCH":1,"HASH_MISMATCH":1,"INVALID_RECORD":2,"MISSING":1,"SIZE_MISMATCH":1,"UNSAFE_OR_UNREADABLE":1});self.assertEqual(out["knowledge_verified"],0)
 def test_source_reference_not_truth(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/"doc.md").write_bytes(b"test claim");c={"entries":[{"id":"a","sha256":sha(b"test claim")}]};m={"a":{"path":"doc.md","anchors":["test","unverified"]}}
   self.assertEqual(check(c,m,r),[{"id":"a","status":"HASH_MATCH","anchor_count":2,"anchors_matched":1}]);m["a"]["path"]="../doc.md"
   with self.assertRaises(ValueError):check(c,m,r)
 def test_source_changed_and_symlink(self):
  with tempfile.TemporaryDirectory() as d:
   r=Path(d);(r/"doc.md").write_bytes(b"other");(r/"link.md").symlink_to(r/"doc.md");c={"entries":[{"id":"a","sha256":sha(b"test")}]};m={"a":{"path":"doc.md","anchors":["other"]}}
   self.assertEqual(check(c,m,r)[0]["status"],"HASH_MISMATCH");self.assertEqual(check(c,m,r)[0]["anchors_matched"],0);m["a"]["path"]="link.md";self.assertEqual(check(c,m,r)[0]["status"],"UNREADABLE")
