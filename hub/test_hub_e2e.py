"""Real RC4 + Hub overlay in a temporary environment with synthetic native exports."""
import argparse,hashlib,json,os,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect
HERE=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(source,ui,binary,shots=None):
 with tempfile.TemporaryDirectory(prefix="hub-rc4-") as work:
  root=Path(work);op=root/"operational";shutil.copytree(source,op,ignore=shutil.ignore_patterns("target","__pycache__","*.sqlite3","*.sqlite3-*","*.pyc"))
  old={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()}
  shutil.copyfile(ui,op/"pensai_app/ui.html")
  new={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()};assert old.keys()==new.keys() and [k for k in old if old[k]!=new[k]]==["pensai_app/ui.html"]
  with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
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
    errors=[];external=[];posts=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def route(r):
     if r.request.url.startswith(url+"/"):r.continue_()
     else:external.append(r.request.url);r.abort()
    page.route("**/*",route)
    page.on("request",lambda r:posts.append(r.post_data_json) if r.url.endswith("/v2/decisions") and r.method=="POST" else None)
    history_dialogs=[]
    def on_dialog(d):
     if "Importare la sintesi storica?" in d.message:
      history_dialogs.append(d.message)
      if len(history_dialogs)==1:d.dismiss()
      else:d.accept()
     else:d.accept()
    page.on("dialog",on_dialog)
    page.goto(url+"/");expect(page.get_by_text("RC4 online")).to_be_visible()
    for source_id,f,title in [("workerImport","worker","Caso sintetico di integrazione"),("foundationImport","foundation","Caso sintetico Foundation"),("coreImport","core","Caso sintetico Core"),("layerImport","layer","Caso sintetico Layer"),("orchestratorImport","orchestrator","Caso sintetico Orchestrator")]:
     page.get_by_text("Altri componenti PENSAI",exact=True).click()
     page.locator("#"+source_id).set_input_files(str(HERE/f"fixture-{f}.json"))
     expect(page.get_by_label("Titolo",exact=True)).to_have_value(title)
     expect(page.locator("#connectBanner")).to_contain_text("Nessun PASS importato")
     assert not posts
    with page.expect_event("dialog"):
     page.locator("#historyImport").set_input_files(str(HERE/"fixture-history.json"))
    expect(page.get_by_text("Decisioni storiche",exact=True)).to_have_count(0)
    expect(page.get_by_label("Titolo",exact=True)).to_have_value("Caso sintetico Orchestrator")
    with page.expect_event("dialog"):
     page.locator("#historyImport").set_input_files(str(HERE/"fixture-history.json"))
    expect(page.get_by_text("Decisioni storiche",exact=True)).to_be_visible()
    assert len(history_dialogs)==2 and not posts
    partial=root/"partial.json";partial.write_text(json.dumps(json.loads((HERE/"fixture-pap.json").read_text())["packets"][0]))
    page.locator("#papImport").set_input_files(str(partial));expect(page.locator("#connectBanner")).to_contain_text("PAP REVIEW_REQUIRED")
    page.get_by_label("Priorità",exact=True).select_option("MEDIUM");page.get_by_label("ID pseudonimo proponente",exact=True).fill("DEMO_TEST")
    page.get_by_role("button",name="Continua").click()
    page.get_by_label("Soglia minima (0–1)").fill("0.4")
    page.get_by_role("button",name="Continua").click()
    expect(page.get_by_label("Sicurezza (giudizio da compilare) alternativa 1",exact=True)).to_have_value("")
    page.get_by_role("button",name="Continua").click()
    expect(page.get_by_label("Sicurezza alternativa 1",exact=True)).to_have_value("UNKNOWN")
    expect(page.get_by_label("Logica alternativa 2",exact=True)).to_have_value("FAIL")
    page.get_by_role("button",name="Continua").click()
    expect(page.get_by_role("button",name="Valuta con governance")).to_be_disabled();assert not posts
    page.get_by_role("button",name="Fase 1: Problema").click()
    page.locator("#papImport").set_input_files(str(HERE/"fixture-pap.json"));expect(page.locator("#connectBanner")).to_contain_text("PAP strutturalmente pronto")
    if shots:shots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(shots/"hub-preflight.png"),full_page=True)
    page.get_by_role("button",name="Fase 5: Esito").click()
    with page.expect_response(lambda r:r.url.endswith("/v2/decisions") and r.request.method=="POST") as response:
     page.get_by_role("button",name="Valuta con governance").click()
    res=response.value;assert res.status==200,res.text();r=res.json()
    assert r["via_unica"]["status"]=="ASTENSIONE" and r["metadata"]["rust_verification"]=="MATCHED" and not r["metadata"]["execution_authorized"]
    with page.expect_download() as ev:page.get_by_role("button",name="Esporta scheda esperienza minima").click()
    cap=root/"capsule.json";ev.value.save_as(cap);p=json.loads(cap.read_text())["payload"]
    assert p["format"]=="PENSAI_EXPERIENCE_0.2" and p["draft_source"]=="ORCHESTRATOR" and p["source_sha256"]==sha(HERE/"fixture-orchestrator.json") and p["pap_sha256"]==sha(HERE/"fixture-pap.json")
    assert not any(v in cap.read_text() for v in ("Caso sintetico","secret input","lessons_learned","PAP-DEMO"))
    db=root/"hub.sqlite";q=subprocess.run([sys.executable,str(HERE/"archive.py"),"--db",str(db),"import",str(cap)],env=env,capture_output=True,text=True);assert q.returncode==0,q.stderr
    if shots:page.screenshot(path=str(shots/"hub-result.png"),full_page=True)
    assert len(posts)==1 and not external and not errors,(len(posts),external,errors)
    browser.close();print("HUB E2E PASS: 5 historical adapters, memory summary, PAP blocks incomplete, explicit RC4 abstention, new capsule, no external request")
  finally:proc.terminate();proc.communicate(timeout=10)
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for a in ["operational","studio","binary"]:p.add_argument("--"+a,type=Path,required=True)
 p.add_argument("--screenshots",type=Path);a=p.parse_args();run(a.operational.resolve(),a.studio.resolve(),a.binary.resolve(),a.screenshots)
