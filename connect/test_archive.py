import json, tempfile, unittest, sqlite3, os
from pathlib import Path
import archive
def fixture():
 p={"format":"PENSAI_EXPERIENCE_0.1","software_version":"0.2.0rc4","algorithm_version":"PENSAI_RISOLVO_2.1","request_id":"12345678-1234-1234-1234-123456789abc","timestamp":"2026-12-30T15:00:00+00:00","status":"ASTENSIONE","rust_verification":"MATCHED","execution_authorized":False,"audit_sequence":1,"audit_head":"a"*64,"risolvo_sha256":None,"browser_sha256":[]}
 return {"payload":p,"sha256":archive.hashobj(p)}
class ArchiveTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)/"journal.sqlite3"
 def tearDown(self):self.tmp.cleanup()
 def test_append_feedback_verify(self):
  env=fixture();p=archive.validate(env)
  with archive.open_archive(self.p,create=True) as db:
   first=archive.append(db,"CAPSULE",p["request_id"],{"capsule":env,"trust":"DECLARED_NOT_AUTHENTICATED"})
   self.assertEqual(first["events"],1)
   next=archive.append(db,"FEEDBACK",p["request_id"],{"outcome":"UNVERIFIED","recorded_at":p["timestamp"],"trust":"HUMAN_DECLARED_UNVERIFIED"})
   self.assertEqual(next["events"],2)
   with self.assertRaises(ValueError):archive.append(db,"CAPSULE",p["request_id"],{"capsule":env,"trust":"DECLARED_NOT_AUTHENTICATED"})
  self.assertEqual(archive.verify(archive.open_archive(self.p))["events"],2)
 def test_tamper_detected(self):
  env=fixture();p=env["payload"]
  with archive.open_archive(self.p,create=True) as db:
   archive.append(db,"CAPSULE",p["request_id"],{"capsule":env,"trust":"DECLARED_NOT_AUTHENTICATED"})
   db.execute("UPDATE events SET event_hash=?",("b"*64,));db.commit()
   with self.assertRaises(ValueError):archive.verify(db)
 def test_unknown_db_unchanged(self):
  with sqlite3.connect(self.p) as db:db.execute("CREATE TABLE decisions (x)")
  os.chmod(self.p,0o600);before=self.p.read_bytes()
  with self.assertRaises(ValueError):archive.open_archive(self.p,create=True)
  self.assertEqual(before,self.p.read_bytes())
 def test_capsule_refuses_extra_or_forgery(self):
  for key,val in [("title","private"),("execution_authorized",True),("audit_head","invalid"),("rust_verification","UNAVAILABLE")]:
   env=fixture();env["payload"][key]=val;env["sha256"]=archive.hashobj(env["payload"])
   with self.assertRaises(ValueError):archive.validate(env)
  env=fixture();env["sha256"]="f"*64
  with self.assertRaises(ValueError):archive.validate(env)
 def test_json_duplicate_keys(self):
  p=Path(self.tmp.name)/"bad.json";p.write_text('{"payload":{},"payload":{}}')
  with self.assertRaises(ValueError):archive.load(p)
if __name__=="__main__":unittest.main()
