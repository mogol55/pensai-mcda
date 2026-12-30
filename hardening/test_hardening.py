import importlib.util,json,os,sqlite3,subprocess,sys,tempfile,unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent.parent
def module(name,p):
    spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
ARCHIVES=[module(n,ROOT/n/"archive.py") for n in ("connect","hub")]
def fixture(a):
    p={"format":"PENSAI_EXPERIENCE_0.1","software_version":"0.2.0rc4","algorithm_version":"PENSAI_RISOLVO_2.1","request_id":"12345678-1234-1234-1234-123456789abc","timestamp":"2026-12-30T15:00:00Z","status":"ASTENSIONE","rust_verification":"MATCHED","execution_authorized":False,"audit_sequence":1,"audit_head":"a"*64,"risolvo_sha256":None,"browser_sha256":[]}
    return {"payload":p,"sha256":a.hashobj(p)}
class ArchiveHardening(unittest.TestCase):
    def test_timestamp_corpus(self):
        for a in ARCHIVES:
            for v,ok in json.loads((ROOT/"hardening/timestamps.json").read_text()):
                with self.subTest(a=a.__name__,v=v):
                    self.assertEqual(a.timestamp(v),ok)
                    e=fixture(a);e["payload"]["timestamp"]=v;e["sha256"]=a.hashobj(e["payload"])
                    if ok:self.assertEqual(a.validate(e)["timestamp"],v)
                    else:
                        with self.assertRaises(ValueError):a.validate(e)
    def test_deep_json_cli_no_traceback_no_database(self):
        for a in ARCHIVES:
            with tempfile.TemporaryDirectory() as t:
                t=Path(t);f=t/"bad.json";f.write_text("["*30000+"]"*30000)
                db=t/"x.db";r=subprocess.run([sys.executable,a.__file__,"--db",str(db),"import",str(f)],capture_output=True,text=True)
                self.assertEqual(r.returncode,1);self.assertIn("RIFIUTATO",r.stderr);self.assertNotIn("Traceback",r.stderr);self.assertFalse(db.exists())
                self.assertEqual(a.decode_json(json.dumps({"x":"["*1000}))["x"],"["*1000)
    def test_append_scans_once_and_validates(self):
        for a in ARCHIVES:
            with tempfile.TemporaryDirectory() as t,closing(a.open_archive(Path(t)/"x.db",True)) as db:
                e=fixture(a);r=e["payload"]["request_id"];p={"capsule":e,"trust":"DECLARED_NOT_AUTHENTICATED"}
                with patch.object(a,"verify",wraps=a.verify) as verify:
                    v=a.append(db,"CAPSULE",r,p);self.assertEqual(verify.call_count,1)
                self.assertEqual(v,a.verify(db))
                with self.assertRaises(ValueError):a.append(db,"FEEDBACK",r,{"outcome":"BAD"})
                self.assertEqual(v,a.verify(db))
    def test_external_anchor_rewrite_truncation_and_growth(self):
        for a in ARCHIVES:
            with tempfile.TemporaryDirectory() as t:
                t=Path(t);(t/"anchors").mkdir();dbpath=t/"x.db";ap=t/"anchors/head.json"
                with closing(a.open_archive(dbpath,True)) as db:
                    e=fixture(a);r=e["payload"]["request_id"];p={"capsule":e,"trust":"DECLARED_NOT_AUTHENTICATED"}
                    v=a.append(db,"CAPSULE",r,p);a.write_anchor(ap,dbpath,v);anchor=a.read_anchor(ap,dbpath)
                    with self.assertRaises(FileExistsError):a.write_anchor(ap,dbpath,v)
                    f={"outcome":"UNVERIFIED","recorded_at":e["payload"]["timestamp"],"trust":"HUMAN_DECLARED_UNVERIFIED"}
                    a.append(db,"FEEDBACK",r,f,anchor);self.assertEqual(a.verify(db,anchor)["events"],2)
                    db.execute("DELETE FROM events WHERE sequence=2");db.commit()
                    # Coherent malicious rewrite of first event, invisible to unanchored verification.
                    e["payload"]["status"]="RACCOMANDAZIONE";e["sha256"]=a.hashobj(e["payload"])
                    h=a.hashobj({"sequence":1,"kind":"CAPSULE","request_id":r,"payload":p,"previous_hash":a.ZERO})
                    db.execute("UPDATE events SET payload=?,event_hash=?",(a.canonical(p),h));db.commit()
                    self.assertTrue(a.verify(db)["valid"])
                    with self.assertRaisesRegex(ValueError,"checkpoint"):a.verify(db,anchor)
                    with self.assertRaisesRegex(ValueError,"checkpoint"):a.append(db,"FEEDBACK",r,f,anchor)
                    db.execute("DELETE FROM events");db.commit()
                    with self.assertRaisesRegex(ValueError,"troncata"):a.verify(db,anchor)
    def test_extra_schema_refused_before_append(self):
        for a in ARCHIVES:
            with tempfile.TemporaryDirectory() as t,closing(a.open_archive(Path(t)/"x.db",True)) as db:
                db.execute("CREATE TRIGGER malicious AFTER INSERT ON events BEGIN DELETE FROM events; END");db.commit()
                with self.assertRaisesRegex(ValueError,"schema"):a.verify(db)
                e=fixture(a)
                with self.assertRaises(ValueError):a.append(db,"CAPSULE",e["payload"]["request_id"],{"capsule":e,"trust":"DECLARED_NOT_AUTHENTICATED"})
    def test_wrong_version_and_duplicate_keys(self):
        for a in ARCHIVES:
            e=fixture(a);e["payload"]["algorithm_version"]="PENSAI_RISOLVO_2.2";e["sha256"]=a.hashobj(e["payload"])
            with self.assertRaises(ValueError):a.validate(e)
            with self.assertRaises(ValueError):a.decode_json('{"x":1,"x":2}')
            with self.assertRaises(ValueError):a.decode_json('{"x":NaN}')
if __name__=="__main__":unittest.main()
