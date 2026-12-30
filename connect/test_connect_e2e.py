"""Real RC4 + browser, synthetic RISOLVO output and dossier. No external network."""
import argparse, hashlib, json, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect
HERE=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(source,ui,binary,shots=None):
 with tempfile.TemporaryDirectory(prefix="connect-rc4-") as tmp:
  tmp=Path(tmp);op=tmp/"operational";shutil.copytree(source,op,ignore=shutil.ignore_patterns("target","__pycache__","*.sqlite3","*.sqlite3-*","*.pyc"))
  old={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()}
  shutil.copyfile(ui,op/"pensai_app/ui.html")
  new={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()}
  assert old.keys()==new.keys() and [k for k in old if old[k]!=new[k]]==["pensai_app/ui.html"]
  with socket.socket() as s:s.bind(("127.0.0.1",0));port=s.getsockname()[1]
  url=f"http://127.0.0.1:{port}";audit=tmp/"audit.sqlite3"
  env={**os.environ,"PENSAI_REQUIRE_RUST":"1","PENSAI_RUST_BIN":str(binary.resolve()),"PYTHONDONTWRITEBYTECODE":"1"};env.pop("PENSAI_API_TOKEN",None)
  proc=subprocess.Popen([sys.executable,"-m","pensai","--audit",str(audit),"serve","--host","127.0.0.1","--port",str(port)],cwd=op,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
  try:
   for _ in range(60):
    try:
     with urlopen(url+"/health",timeout=1) as r:assert json.load(r)["software_version"]=="0.2.0rc4";break
    except OSError:time.sleep(.15)
   else:raise RuntimeError("RC4 offline")
   with sync_playwright() as pw:
    args={"headless":True}
    if os.environ.get("CHROMIUM_PATH"):args["executable_path"]=os.environ["CHROMIUM_PATH"]
    browser=pw.chromium.launch(**args);page=browser.new_page(viewport={"width":1440,"height":920},accept_downloads=True)
    errors=[];external=[];posts=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def route(r):
     if r.request.url.startswith(url+"/"):r.continue_()
     else:external.append(r.request.url);r.abort()
    page.route("**/*",route)
    page.on("request",lambda r:posts.append(r.post_data_json) if r.url.endswith("/v2/decisions") and r.method=="POST" else None)
    page.on("dialog",lambda d:d.accept())
    page.goto(url+"/");expect(page.get_by_text("RC4 online")).to_be_visible()
    page.locator("#risolvoImport").set_input_files(str(HERE/"fixture-risolvo.json"))
    expect(page.get_by_label("Titolo",exact=True)).to_have_value("Caso sintetico di integrazione")
    expect(page.locator("#connectBanner")).to_contain_text("Nessun PASS importato")
    expect(page.get_by_label("Scadenza",exact=True)).to_have_value("")
    expect(page.get_by_label("Priorità",exact=True)).to_have_value("")
    page.locator("#browserImport").set_input_files(str(HERE/"fixture-browser.json"))
    expect(page.locator("#connectBanner")).to_contain_text("1 fonti Browser")
    assert not posts
    if shots:shots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(shots/"connect-import.png"),full_page=True)
    page.get_by_label("Scadenza",exact=True).fill("2027-01-31")
    page.get_by_label("Priorità",exact=True).select_option("MEDIUM")
    page.get_by_label("ID pseudonimo proponente",exact=True).fill("PROP_TEST")
    page.get_by_role("button",name="Continua").click()
    expect(page.get_by_label("Soglia minima (0–1)")).to_have_value("")
    page.get_by_label("Soglia minima (0–1)").fill("0.4")
    page.get_by_role("button",name="Continua").click()
    expect(page.get_by_label("Efficacia alternativa 1",exact=True)).to_have_value("0.9")
    page.get_by_role("button",name="Continua").click()
    expect(page.get_by_label("Sicurezza alternativa 1",exact=True)).to_have_value("UNKNOWN")
    expect(page.get_by_label("Fattibilità alternativa 2",exact=True)).to_have_value("FAIL")
    expect(page.get_by_label("Confidenza alternativa 1",exact=True)).to_have_value("")
    if shots:page.screenshot(path=str(shots/"connect-gates.png"),full_page=True)
    page.get_by_role("button",name="Continua").click()
    def evaluate(status,selected):
     with page.expect_response(lambda r:r.url.endswith("/v2/decisions") and r.request.method=="POST") as response:
      page.get_by_role("button",name="Valuta con governance").click()
     res=response.value;assert res.status==200,res.text();r=res.json()
     assert r["via_unica"]["status"]==status and r["via_unica"]["option_id"]==selected,r
     assert r["metadata"]["rust_verification"]=="MATCHED" and r["metadata"]["execution_authorized"] is False
     expect(page.locator("#resultFocus")).to_be_visible();return r
    r=evaluate("ASTENSIONE",None);assert all(not x["eligible"] for x in r["options"]);assert posts[0]["alternatives"][0]["evidence"]==[]
    page.get_by_role("button",name="Fase 4: Controlli").click()
    page.get_by_label("Fonte Browser alternativa 1",exact=True).select_option(index=1)
    page.get_by_role("button",name="Collega fonte Browser alternativa 1",exact=True).click()
    expect(page.get_by_label("Esito evidenza 1 alternativa 1")).to_have_value("UNDETERMINED")
    expect(page.get_by_label("Revisore 1 alternativa 1")).to_have_value("")
    expect(page.get_by_label("Attestazione indipendente evidenza 1 alternativa 1")).not_to_be_checked()
    page.get_by_label("Revisore 1 alternativa 1").fill("REV_TEST")
    page.get_by_label("Esito evidenza 1 alternativa 1").select_option("SUPPORTS")
    page.get_by_label("Attestazione indipendente evidenza 1 alternativa 1").check()
    for gate in ["Logica","Etica","Sicurezza","Fattibilità","Incertezza","Revisibilità"]:page.get_by_label(gate+" alternativa 1",exact=True).select_option("PASS")
    page.get_by_label("Rischio alternativa 1",exact=True).fill("0.2")
    page.get_by_label("Confidenza alternativa 1",exact=True).fill("0.8")
    page.get_by_role("button",name="Fase 5: Esito").click()
    r=evaluate("RACCOMANDAZIONE","op1");assert abs(r["via_unica"]["score"]-.85)<1e-12
    raw=json.dumps(posts[-1]);assert "https://example.org" not in raw and "Test: non" not in raw and "fixture-connect" not in raw
    assert posts[-1]["alternatives"][0]["evidence"][0]["source_id"].startswith("WEB_")
    with page.expect_download() as ev:page.get_by_role("button",name="Esporta scheda esperienza minima").click()
    capsule=tmp/"capsule.json";ev.value.save_as(capsule);obj=json.loads(capsule.read_text())
    assert obj["payload"]["audit_head"]==r["metadata"]["audit"]["head"]
    assert obj["payload"]["risolvo_sha256"]==sha(HERE/"fixture-risolvo.json") and obj["payload"]["browser_sha256"]==[sha(HERE/"fixture-browser.json")]
    assert "Caso sintetico" not in capsule.read_text() and "Opzione Alfa" not in capsule.read_text() and "example.org" not in capsule.read_text()
    journal=tmp/"exp.sqlite3";test=subprocess.run([sys.executable,str(HERE/"archive.py"),"--db",str(journal),"import",str(capsule)],capture_output=True,text=True,env=env);assert test.returncode==0,test.stderr
    fb=subprocess.run([sys.executable,str(HERE/"archive.py"),"--db",str(journal),"feedback",r["metadata"]["request_id"],"UNVERIFIED"],capture_output=True,text=True,env=env);assert fb.returncode==0,fb.stderr;assert json.loads(fb.stdout)["events"]==2
    if shots:page.screenshot(path=str(shots/"connect-result.png"),full_page=True)
    assert len(posts)==2 and not external and not errors,(len(posts),external,errors)
    browser.close()
    with urlopen(url+"/v2/audit/verify") as q:assert json.load(q)["events"]==2
    print("CONNECT E2E PASS: imported native RISOLVO export + dossier, initially abstains, manual synthetic review, RC4 score verified, local capsule and feedback archive, no external request")
  finally:proc.terminate();proc.communicate(timeout=10)
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for a in ["operational","studio","binary"]:p.add_argument("--"+a,type=Path,required=True)
 p.add_argument("--screenshots",type=Path);a=p.parse_args();run(a.operational.resolve(),a.studio.resolve(),a.binary.resolve(),a.screenshots)
