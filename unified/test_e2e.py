"""Experimental UI with exact RC4 / Rust / SQLite audit, synthetic cases only."""
import argparse,hashlib,json,os,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect
HERE=Path(__file__).parent
def sha(data):return hashlib.sha256(data).hexdigest()
def run(source,ui,binary,shots=None):
 with tempfile.TemporaryDirectory(prefix="tra-lab-") as work:
  root=Path(work);op=root/"operational";shutil.copytree(source,op,ignore=shutil.ignore_patterns("target","__pycache__","*.sqlite3","*.sqlite3-*","*.pyc"))
  old={str(p.relative_to(op)):sha(p.read_bytes()) for p in op.rglob("*") if p.is_file()}
  shutil.copyfile(ui,op/"pensai_app/ui.html")
  new={str(p.relative_to(op)):sha(p.read_bytes()) for p in op.rglob("*") if p.is_file()}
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
     if "Importare il profilo sperimentale TRA" in d.message:
      dialogs.append(d.message)
      if len(dialogs)==1:d.dismiss()
      else:d.accept()
     else:d.accept()
    page.on("dialog",dialog)
    page.goto(url+"/");expect(page.get_by_text("RC4 online")).to_be_visible()
    with page.expect_event("dialog"):page.locator("#traImport").set_input_files(str(HERE.parent/"tra/fixture-tra.json"))
    expect(page.get_by_label("Titolo",exact=True)).to_have_value("")
    with page.expect_event("dialog"):page.locator("#traImport").set_input_files(str(HERE.parent/"tra/fixture-tra.json"))
    expect(page.get_by_label("Titolo",exact=True)).to_have_value("Caso sintetico TRA")
    assert len(dialogs)==2 and not posts
    # Consult all reference overlays while the TRA profile remains active.
    page.get_by_label("Cerca concetti LOGOS").fill("risk")
    page.get_by_label("Framework governance").select_option("GDPR")
    source={"url":"https://example.org/","requested_url":"https://example.org/","redirects":[],"host":"example.org","title":"Fonte Navigator prova","retrieved_at":"2026-12-31T04:00:00+00:00","content_type":"text/html","body_sha256":"a"*64,"body_bytes":100}
    nav={"format":"PENSAI_NAVIGATOR_SOURCES_1.0","status":"UNVERIFIED_CONTENT","index_sha256":"b"*64,"query_term_count":1,"matched_count":1,"sources":[source],"distinct_hosts":1,"distinct_content_hashes":1,"independence":"NOT_ESTABLISHED","verification":"DECLARED_HTTPS_AND_FINGERPRINT_ONLY","decision_authorized":False}
    nf=root/"nav.json";nf.write_text(json.dumps(nav));page.locator("#navigatorImport").set_input_files(str(nf))
    expect(page.locator("#navigatorResults")).to_contain_text("indipendenza NON ACCERTATA")
    expect(page.get_by_label("Titolo",exact=True)).to_have_value("Caso sintetico TRA")
    assert not posts
    if shots:shots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(shots/"tra-import.png"),full_page=True)
    page.get_by_label("Priorità",exact=True).select_option("MEDIUM");page.get_by_label("ID pseudonimo proponente",exact=True).fill("DEMO_TEST")
    page.get_by_role("button",name="Continua").click()
    page.get_by_role("button",name="Continua").click()
    page.get_by_role("button",name="Continua").click()
    expect(page.get_by_label("Sicurezza alternativa 1",exact=True)).to_have_value("UNKNOWN")
    expect(page.get_by_label("Rischio alternativa 1",exact=True)).to_have_value("")
    page.get_by_role("button",name="Continua").click()
    def evaluate(status,selected):
     with page.expect_response(lambda r:r.url.endswith("/v2/decisions") and r.request.method=="POST") as response:
      page.get_by_role("button",name="Valuta con governance").click()
     res=response.value;assert res.status==200,res.text();raw=res.text();out=json.loads(raw)
     assert out["via_unica"]["status"]==status and out["via_unica"]["option_id"]==selected,out
     assert out["metadata"]["rust_verification"]=="MATCHED" and out["metadata"]["execution_authorized"] is False
     expect(page.get_by_role("heading",name="Revisione del costo · TRA")).to_be_visible()
     return out,raw
    first,_=evaluate("ASTENSIONE",None);assert all(not x["eligible"] for x in first["options"])
    expect(page.get_by_text("Nessun suggerimento di sostituzione per costo.")).to_be_visible()
    # Modify a bound value through the real UI. The submission must be refused.
    page.get_by_role("button",name="Fase 3: Alternative").click()
    page.get_by_label("Convenienza monetaria alternativa 1",exact=True).fill("0.77")
    page.get_by_role("button",name="Fase 5: Esito").click()
    page.get_by_role("button",name="Valuta con governance").click()
    expect(page.get_by_role("alert")).to_contain_text("reimporta il profilo");assert len(posts)==1
    page.get_by_role("button",name="Fase 3: Alternative").click()
    page.get_by_label("Convenienza monetaria alternativa 1",exact=True).fill("1")
    page.get_by_role("button",name="Fase 4: Controlli").click()
    for i in [1,2]:
     for gate in ["Logica","Etica","Sicurezza","Fattibilità","Incertezza","Revisibilità"]:page.get_by_label(gate+" alternativa "+str(i),exact=True).select_option("PASS")
     page.get_by_role("button",name="Aggiungi evidenza alternativa "+str(i),exact=True).click()
     page.get_by_label("Fonte 1 alternativa "+str(i),exact=True).fill("SRC_"+str(i))
     page.get_by_label("Revisore 1 alternativa "+str(i),exact=True).fill("REV_TEST")
     page.get_by_label("Esito evidenza 1 alternativa "+str(i),exact=True).select_option("SUPPORTS")
     page.get_by_label("Attestazione indipendente evidenza 1 alternativa "+str(i),exact=True).check()
     page.get_by_label("Rischio alternativa "+str(i),exact=True).fill("0.2")
     page.get_by_label("Confidenza alternativa "+str(i),exact=True).fill("0.8")
    page.get_by_role("button",name="Fase 5: Esito").click()
    outcome,raw=evaluate("RACCOMANDAZIONE","PAY")
    expect(page.get_by_text("Alternativa meno costosa da riesaminare: FREE")).to_be_visible()
    expect(page.get_by_role("button",name="Esporta scheda esperienza minima")).to_have_count(0)
    with page.expect_download() as ev:page.get_by_role("button",name="Esporta ricevuta TRA minima").click()
    dest=root/"receipt.json";ev.value.save_as(dest);receipt=json.loads(dest.read_text());p=receipt["payload"]
    assert p["request_sha256"]==sha(posts[-1].encode()) and p["response_sha256"]==sha(raw.encode())
    assert p["audit_head"]==outcome["metadata"]["audit"]["head"] and p["audit_sequence"]==2
    assert p["execution_authorized"] is False and p["changes_via_unica"] is False
    assert p["advisory_status"]=="HUMAN_REVIEW_COST_PREFERENCE"
    assert receipt["sha256"]==sha(json.dumps(p,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode())
    assert not any(v in dest.read_text() for v in ("Caso sintetico","FREE","cost_cents","saved_cents"))
    assert not any(v in posts[-1] for v in ("cost_cents","budget_cents","no_usable_free_reason","PENSAI_TRA_PROFILE","example.org","Fonte Navigator prova"))
    assert len(posts)==2 and not external and not errors,(len(posts),external,errors)
    if shots:page.screenshot(path=str(shots/"tra-review.png"),full_page=True)
    page.get_by_role("button",name="Carica esempio").click()
    expect(page.get_by_text("Nessun dossier Navigator caricato.")).to_be_visible()
    expect(page.get_by_text("Profilo TRA attivo",exact=False)).to_have_count(0)
    browser.close()
   with urlopen(url+"/v2/audit/verify") as q:assert json.load(q)["events"]==2
   print("UNIFIED E2E PASS: coexisting TRA and Navigator, reset, decline/accept import, abstention, tamper blocked, RC4 recommendation unchanged, advisory, hash receipt, audit and zero external requests")
  finally:proc.terminate();proc.communicate(timeout=10)
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for a in ["operational","studio","binary"]:p.add_argument("--"+a,type=Path,required=True)
 p.add_argument("--screenshots",type=Path);a=p.parse_args();run(a.operational.resolve(),a.studio.resolve(),a.binary.resolve(),a.screenshots)
