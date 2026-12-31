import hashlib,os,tarfile,tempfile,unittest,sys,threading,json
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import install as I
ROOT=Path(__file__).resolve().parent.parent
class Installer(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
  self.root=Path(self.t.name).resolve();(self.root/"operational/pensai_app").mkdir(parents=True);(self.root/"data").mkdir()
  self.ui=self.root/I.UI;self.ui.write_bytes(b"frozen UI")
  self.mod=self.ui.parent/"module.py";self.mod.write_text("x=1\n")
  self.manifest={k:I.digest(self.root/k) for k in (I.UI,"operational/pensai_app/module.py")}
  (self.root/"data/rc4-ui-original.html").write_bytes(self.ui.read_bytes())
  (self.root/"SHA256SUMS").write_text("".join(f"{h}  ./{k}\n" for k,h in self.manifest.items()))
  with tarfile.open(self.root/"pensai.tar.gz","w:gz") as t:
   for n in ("SHA256SUMS","operational"):t.add(self.root/n,arcname="./"+n)
  self.result,self.h=I.source_payload(ROOT)
  self.h.PACKAGE_SHA=I.digest(self.root/"pensai.tar.gz")
  self.p=patch.object(I,"source_payload",return_value=(self.result,self.h));self.p.start();self.addCleanup(self.p.stop)
  self.audit={"valid":True,"events":10,"head":"a"*64}
  self.new=I.sha(self.result["unified/ui.html"])
 def runtime(self,port,h):
  self.assertEqual(I.digest(self.ui),h);return self.audit
 def test_check_install_idempotence_restore(self):
  orig=self.ui.read_bytes()
  with patch.object(self.h,"runtime",side_effect=self.runtime):
   self.assertEqual(I.operate(self.root,ROOT,8766,check=True)["mode"],"CHECK_ONLY")
   self.assertFalse((self.root/"data/unified-1.0").exists())
   self.assertEqual(I.operate(self.root,ROOT,8766)["current_ui"],self.new)
   self.assertEqual(I.operate(self.root,ROOT,8766)["current_ui"],self.new)
   self.assertEqual(I.operate(self.root,ROOT,8766,restore=True)["mode"],"RESTORED")
  self.assertEqual(self.ui.read_bytes(),orig);self.assertEqual(I.digest(self.mod),self.manifest["operational/pensai_app/module.py"])
  self.assertTrue((self.root/"data/unified-1.0/tools/navigator/navigator.py").is_file())
 def test_unknown_ui(self):
  self.ui.write_bytes(b"foreign")
  with self.assertRaisesRegex(ValueError,"sconosciuta"):I.operate(self.root,ROOT,8766,check=True)
 def test_tampered_engine(self):
  self.mod.write_text("x=2\n")
  with self.assertRaisesRegex(ValueError,"modificato"):I.operate(self.root,ROOT,8766,check=True)
 def test_rollback_on_audit_change(self):
  orig=self.ui.read_bytes();calls=[]
  def changed(port,h):
   calls.append(h);return self.audit if len(calls)<3 else {**self.audit,"events":11}
  with patch.object(self.h,"runtime",side_effect=changed):
   with self.assertRaisesRegex(ValueError,"Audit cambiato"):I.operate(self.root,ROOT,8766)
  self.assertEqual(self.ui.read_bytes(),orig)
 def test_existing_sidecar_tamper(self):
  with patch.object(self.h,"runtime",side_effect=self.runtime):
   I.operate(self.root,ROOT,8766)
   p=self.root/"data/unified-1.0/tools/navigator/navigator.py";p.write_text("changed")
   with self.assertRaisesRegex(ValueError,"Sidecar modificato"):I.operate(self.root,ROOT,8766)
  self.assertEqual(I.digest(self.ui),self.new)
 def test_real_loopback_swap(self):
  owner=self
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_GET(self):
    if self.path=="/":b=owner.ui.read_bytes()
    elif self.path=="/health":b=json.dumps({"status":"alive","software_version":"0.2.0rc4"}).encode()
    elif self.path=="/v2/audit/verify":b=json.dumps(owner.audit).encode()
    else:self.send_error(404);return
    self.send_response(200);self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
  with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
   thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
   try:
    port=server.server_port
    self.assertEqual(I.operate(self.root,ROOT,port)["audit"],self.audit)
    self.assertEqual(I.operate(self.root,ROOT,port,restore=True)["audit"],self.audit)
   finally:server.shutdown();thread.join()
 def test_bad_tar(self):
  with (self.root/"pensai.tar.gz").open("ab") as f:f.write(b"x")
  with self.assertRaisesRegex(ValueError,"pacchetto congelato"):I.operate(self.root,ROOT,8766,check=True)
if __name__=="__main__":unittest.main()
