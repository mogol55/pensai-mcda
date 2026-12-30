import os,tarfile,tempfile,unittest,sys,subprocess
from pathlib import Path
from unittest.mock import patch
import install as I
ROOT=Path(__file__).resolve().parent.parent
class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.r=Path(self.t.name).resolve()
        (self.r/"operational/pensai_app").mkdir(parents=True)
        (self.r/"data").mkdir()
        self.ui=self.r/I.UI;self.ui.write_bytes(b"frozen UI")
        self.mod=self.ui.parent/"module.py";self.mod.write_text("x=1\ndef f():return x+1\n")
        (self.r/"LICENSE").write_text("licence")
        self.manifest={k:I.digest(self.r/k) for k in (I.UI,"operational/pensai_app/module.py","LICENSE")}
        self.dirs={"operational","operational/pensai_app"}
        (self.r/"data/rc4-ui-original.html").write_bytes(self.ui.read_bytes())
        mf=self.r/"SHA256SUMS";mf.write_text("".join(f"{h}  ./{k}\n" for k,h in self.manifest.items()))
        with tarfile.open(self.r/"pensai.tar.gz","w:gz") as tar:
            for n in ("SHA256SUMS","operational","LICENSE"):tar.add(self.r/n,arcname="./"+n)
        self.pin=patch.object(I,"PACKAGE_SHA",I.digest(self.r/"pensai.tar.gz"));self.pin.start()
        self.audit={"valid":True,"events":9,"head":"a"*64}
    def tearDown(self):
        self.pin.stop();self.t.cleanup()
    def test_exact_inventory_extra_file_dir_symlink_and_tamper(self):
        m,d=I.package_manifest(self.r);self.assertEqual(m,self.manifest);self.assertEqual(I.verify_engine(self.r,m,d),0)
        extra=self.ui.parent/"extra.py";extra.write_text("x=2")
        with self.assertRaises(ValueError):I.verify_engine(self.r,m,d)
        extra.unlink();extra.mkdir()
        with self.assertRaises(ValueError):I.verify_engine(self.r,m,d)
        extra.rmdir();extra.symlink_to(self.mod)
        with self.assertRaises(ValueError):I.verify_engine(self.r,m,d)
        extra.unlink();self.mod.write_text("changed")
        with self.assertRaisesRegex(ValueError,"modificato"):I.verify_engine(self.r,m,d)
    def test_cache_exact_only(self):
        env={**os.environ};env.pop("PYTHONDONTWRITEBYTECODE",None);env.pop("PYTHONPYCACHEPREFIX",None)
        subprocess.run([sys.executable,"-c","import module"],cwd=self.mod.parent,env=env,check=True)
        self.assertEqual(I.verify_engine(self.r,self.manifest,self.dirs),1)
        p=next(self.mod.parent.glob("__pycache__/*.pyc"));b=bytearray(p.read_bytes());b[-1]^=1;p.write_bytes(b)
        with self.assertRaisesRegex(ValueError,"cache diversa"):I.verify_engine(self.r,self.manifest,self.dirs)
    def mock_runtime(self,port,h):
        self.assertEqual(I.digest(self.ui),h)
        return self.audit
    def test_install_check_idempotent_restore(self):
        prior=self.ui.read_bytes()
        with patch.object(I,"runtime",side_effect=self.mock_runtime):
            self.assertTrue(I.operate(self.r,ROOT,"hub",8766,check=True)["valid"])
            self.assertFalse((self.r/"data/hardening-0.2.1").exists())
            result=I.operate(self.r,ROOT,"hub",8766)
            self.assertEqual(result["current_ui"],I.PINS["hub/ui.html"])
            self.assertEqual(result,I.operate(self.r,ROOT,"hub",8766))
            self.assertEqual(I.operate(self.r,ROOT,"hub",8766,restore=True)["current_ui"],I.sha(prior))
        self.assertEqual(self.ui.read_bytes(),prior)
        self.assertEqual(I.digest(self.mod),self.manifest["operational/pensai_app/module.py"])
        self.assertTrue((self.r/"data/hardening-0.2.1/archive-hub.py").exists())
    def test_rollback_on_audit_change(self):
        prior=self.ui.read_bytes();calls=[]
        def changed(port,h):
            self.assertEqual(I.digest(self.ui),h);calls.append(h)
            return self.audit if len(calls)<3 else {**self.audit,"events":10}
        with patch.object(I,"runtime",side_effect=changed):
            with self.assertRaisesRegex(ValueError,"audit cambiato"):I.operate(self.r,ROOT,"connect",8766)
        self.assertEqual(self.ui.read_bytes(),prior)
        self.assertEqual(I.digest(self.mod),self.manifest["operational/pensai_app/module.py"])
    def test_payload_tamper_and_missing_maintenance(self):
        import shutil
        stage=self.r/"stage";stage.mkdir()
        for rel in I.PINS:
            p=stage/rel;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/rel,p)
        (stage/"hub/ui.html").write_text("altered")
        with self.assertRaisesRegex(ValueError,"payload"):I.payload(stage)
        r=subprocess.run([sys.executable,I.__file__,"--target","hub","--root",str(self.r)],capture_output=True,text=True)
        self.assertEqual(r.returncode,1)
        self.assertIn("maintenance",r.stderr)
    def test_real_loopback_http_and_body_hash(self):
        import json,threading
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        owner=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                if self.path=="/":body=owner.ui.read_bytes()
                elif self.path=="/health":body=json.dumps({"status":"alive","software_version":"0.2.0rc4"}).encode()
                elif self.path=="/v2/audit/verify":body=json.dumps(owner.audit).encode()
                else:self.send_error(404);return
                self.send_response(200);self.end_headers();self.wfile.write(body)
        with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
            th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
            try:
                self.assertEqual(I.runtime(server.server_port,I.digest(self.ui)),self.audit)
                with self.assertRaisesRegex(ValueError,"UI servita"):I.runtime(server.server_port,"f"*64)
            finally:server.shutdown();th.join()
    def test_pinned_tar_rejects_replacement(self):
        with (self.r/"pensai.tar.gz").open("ab") as f:f.write(b"x")
        with self.assertRaisesRegex(ValueError,"pacchetto congelato"):I.package_manifest(self.r)
if __name__=="__main__":unittest.main()
