import os,sqlite3,tempfile,unittest,json
from pathlib import Path
import history,archive,browser_bridge
class HistoryTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.db=self.root/"legacy.sqlite"
  with sqlite3.connect(self.db) as c:
   for name,cols in history.TABLES.items():c.execute('CREATE TABLE "'+name+'" ('+','.join('"'+x+'"' for x in cols)+')')
   c.execute("INSERT INTO decisions(id,input_json,output_json) VALUES('private-id','secret input','secret output')")
   c.execute("INSERT INTO reward_events(verified,note) VALUES(1,'secret note')")
   c.execute("INSERT INTO lessons_learned(status,lesson) VALUES('PROPOSED','secret lesson')")
 def tearDown(self):self.tmp.cleanup()
 def test_read_only_counts_minimal(self):
  before=self.db.read_bytes();s=history.summarize(self.db);self.assertEqual(self.db.read_bytes(),before)
  self.assertEqual(s["payload"]["counts"]["decisions"],1);self.assertEqual(s["payload"]["reward_marked_verified"],1);self.assertNotIn("secret",json.dumps(s));self.assertNotIn("private-id",json.dumps(s))
  self.assertEqual(s["sha256"],history.hashobj(s["payload"]))
 def test_reject_unknown_and_pending(self):
  with sqlite3.connect(self.db) as c:c.execute("CREATE TABLE unrelated(a)")
  with self.assertRaises(ValueError):history.summarize(self.db)
 def test_reject_wal(self):
  Path(str(self.db)+"-wal").write_bytes(b"not empty")
  with self.assertRaises(ValueError):history.summarize(self.db)
 def test_browser_url_filter(self):
  for u in ["http://example.org","https://127.0.0.1/","https://user:pass@example.org","https://example.org/?token=x","https://example.org/#x"]:
   with self.assertRaises(ValueError):browser_bridge.check_url(u)
  self.assertEqual(browser_bridge.check_url("https://example.org/"),"https://example.org/")
 def test_new_archive_and_old_capsule(self):
  p={"format":"PENSAI_EXPERIENCE_0.2","software_version":"0.2.0rc4","algorithm_version":"PENSAI_RISOLVO_2.1","request_id":"12345678-1234-1234-1234-123456789abc","timestamp":"2026-12-30T15:00:00+00:00","status":"ASTENSIONE","rust_verification":"MATCHED","execution_authorized":False,"audit_sequence":1,"audit_head":"a"*64,"draft_source":"LAYER","source_sha256":"b"*64,"pap_sha256":"c"*64,"pap_preflight":"STRUCTURALLY_READY","browser_sha256":[]}
  e={"payload":p,"sha256":archive.hashobj(p)};self.assertEqual(archive.validate(e),p)
  with archive.open_archive(self.root/"hub.sqlite",create=True) as db:archive.append(db,"CAPSULE",p["request_id"],{"capsule":e,"trust":"DECLARED_NOT_AUTHENTICATED"});self.assertEqual(archive.verify(db)["events"],1)
  p["pap_preflight"]="NOT_ATTACHED";e["sha256"]=archive.hashobj(p)
  with self.assertRaises(ValueError):archive.validate(e)
  p={k:v for k,v in p.items() if k not in {"draft_source","source_sha256","pap_sha256","pap_preflight"}};p.update(format="PENSAI_EXPERIENCE_0.1",risolvo_sha256=None)
  self.assertEqual(archive.validate({"payload":p,"sha256":archive.hashobj(p)}),p)
if __name__=="__main__":unittest.main()
