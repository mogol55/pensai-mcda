"""LOGOS consultation cannot affect RC4 requests, results, audit or networking."""
import argparse,hashlib,json,os,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect
HERE=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(source,ui,binary,shots=None):
 with tempfile.TemporaryDirectory(prefix="logos-lab-") as work:
  root=Path(work);op=root/"operational";shutil.copytree(source,op,ignore=shutil.ignore_patterns("target","__pycache__","*.sqlite3","*.sqlite3-*","*.pyc"))
  old={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()}
  shutil.copyfile(ui,op/"pensai_app/ui.html")
  new={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()}
  assert old.keys()==new.keys() and [k for k in old if old[k]!=new[k]]==["pensai_app/ui.html"]
  with socket.socket() as sock:sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
  url=f"http://127.0.0.1:{port}";audit=root/"audit.sqlite3"
  env={**os.environ,"PENSAI_REQUIRE_RUST":"1","PENSAI_RUST_BIN":str(binary.resolve()),"PYTHONDONTWRITEBYTECODE":"1"};env.pop("PENSAI_API_TOKEN",None)
  proc=subprocess.Popen([sys.executable,"-m","pensai","--audit",str(audit),"serve","--host","127.0.0.1","--port",str(port)],cwd=op,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   for _ in range(60):
    try:
     with urlopen(url+"/health",timeout=1) as r:assert json.load(r)["software_version"]=="0.2.0rc4";break
    except OSError:time.sleep(.15)
   else:raise RuntimeError("RC4 offline")
   with sync_playwright() as pw:
    browser=pw.chromium.launch(headless=True);page=browser.new_page(viewport={"width":1440,"height":920},accept_downloads=True)
    errors=[];external=[];posts=[];dialogs=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def route(r):
     if r.request.url.startswith(url+"/"):r.continue_()
     else:external.append(r.request.url);r.abort()
    page.route("**/*",route)
    page.on("request",lambda r:posts.append(r.post_data) if r.url.endswith("/v2/decisions") and r.method=="POST" else None)
    def dialog(d):
     if "Consultare le schede locali?" in d.message:
      dialogs.append(d.message)
      if len(dialogs)==1:d.dismiss()
      else:d.accept()
     else:d.accept()
    page.on("dialog",dialog)
    page.goto(url+"/");expect(page.get_by_text("RC4 online")).to_be_visible()
    page.get_by_role("button",name="Carica esempio").click()
    q=page.get_by_label("Cerca concetti LOGOS")
    q.fill("riesgo");expect(page.locator("#logosResults")).to_contain_text("PEN-0023")
    page.get_by_label("Lingua LOGOS").select_option("it")
    expect(page.locator("#logosResults")).to_contain_text("NON_SO")
    page.get_by_label("Lingua LOGOS").select_option("all")
    pack={"format":"PENSAI_LOGOS_LOCAL_LEXICON_1.0","status":"LOCAL_UNREVIEWED","source_sha256":"53a194faff7457e262287d3b49c51642d7b68617ad1aa53f9d7a035b5a61805f","count":1,"forms":["albero"]}
    good=root/"lex.json";good.write_text(json.dumps(pack))
    page.locator("#logosLocalImport").set_input_files(str(good))
    expect(page.get_by_text("1 forme locali non validate",exact=False)).to_be_visible()
    q=page.get_by_label("Cerca concetti LOGOS");q.fill("albero")
    expect(page.locator("#logosResults")).to_contain_text("FORMA_PRESENTE_NON_VALIDATA")
    pack["gates"]={"safety":"PASS"};bad=root/"bad.json";bad.write_text(json.dumps(pack))
    page.locator("#logosLocalImport").set_input_files(str(bad))
    expect(page.get_by_text("LOGOS: pacchetto rifiutato.")).to_be_visible()
    assert not posts
    expect(page.get_by_label("Titolo",exact=True)).to_have_value("Organizzare attività di prova")
    if shots:shots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(shots/"logos-local.png"),full_page=True)
    def evaluate():
     for _ in range(4):page.get_by_role("button",name="Continua").click()
     with page.expect_response(lambda r:r.url.endswith("/v2/decisions") and r.request.method=="POST") as response:
      page.get_by_role("button",name="Valuta con governance").click()
     res=response.value;assert res.status==200,res.text();x=res.json()
     assert x["via_unica"]["status"]=="RACCOMANDAZIONE" and x["via_unica"]["option_id"]=="B"
     assert abs(x["via_unica"]["score"]-.9091666666666666)<1e-12
     assert x["metadata"]["rust_verification"]=="MATCHED" and not x["metadata"]["execution_authorized"]
     return x
    a=evaluate()
    assert not any(v in posts[0] for v in ("LOGOS","albero","PEN-0023","riesgo"))
    page.get_by_role("button",name="Carica esempio").click()
    expect(page.get_by_text("Nessun lessico locale caricato.")).to_be_visible()
    page.get_by_label("Cerca concetti LOGOS").fill("albero")
    expect(page.locator("#logosResults")).to_contain_text("NON_SO")
    b=evaluate();assert posts[0]==posts[1] and a["via_unica"]==b["via_unica"] and a["options"]==b["options"]
    assert a["metadata"]["audit"]["sequence"]==1 and b["metadata"]["audit"]["sequence"]==2
    assert len(posts)==2 and not external and not errors,(len(posts),external,errors)
    browser.close()
   with urlopen(url+"/v2/audit/verify") as q:assert json.load(q)["events"]==2
   print("LOGOS E2E PASS: multilingual search, NON_SO, local import, injection rejected, byte-identical RC4 requests/results, audit and zero external requests")
  finally:proc.terminate();proc.communicate(timeout=10)
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for a in ["operational","studio","binary"]:p.add_argument("--"+a,type=Path,required=True)
 p.add_argument("--screenshots",type=Path);a=p.parse_args();run(a.operational.resolve(),a.studio.resolve(),a.binary.resolve(),a.screenshots)
