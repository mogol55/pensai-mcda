"""SAPIENS consultation cannot affect RC4 requests, results, audit or networking."""
import argparse,hashlib,json,os,shutil,socket,subprocess,sys,tempfile,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect
HERE=Path(__file__).parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(source,ui,binary,shots=None):
 with tempfile.TemporaryDirectory(prefix="sapiens-lab-") as work:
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
    expect(page.get_by_text("36/36 impronte delle fonti confermate",exact=False)).to_be_visible()
    expect(page.get_by_text("2057/2230 impronte corrispondenti",exact=False)).to_be_visible()
    expect(page.get_by_text("13323 testi sottoposti a triage",exact=False)).to_be_visible()
    q=page.get_by_label("Cerca riferimenti SAPIENS")
    q.fill("pareto");expect(page.locator("#sapiensResults")).to_contain_text("Enciclopedia: Pareto")
    page.get_by_label("Categoria SAPIENS").select_option("costituzione")
    expect(page.locator("#sapiensResults")).to_contain_text("NON_SO")
    q.fill("zzyxxy");expect(page.locator("#sapiensResults")).to_contain_text("NON_SO")
    page.get_by_label("Categoria SAPIENS").select_option("all");q.fill("sintesi locale dimostrativa")
    with page.expect_event("dialog"):page.locator("#sapiensLocalImport").set_input_files(str(HERE/"fixture-local.json"))
    expect(page.locator("#sapiensResults")).to_contain_text("NON_SO")
    with page.expect_event("dialog"):page.locator("#sapiensLocalImport").set_input_files(str(HERE/"fixture-local.json"))
    expect(page.locator("#sapiensResults")).to_contain_text("Sintesi locale dimostrativa")
    with page.expect_event("dialog"):page.locator("#sapiensInventoryImport").set_input_files(str(HERE/"fixture-inventory.json"))
    expect(page.get_by_text("Inventario locale dichiarato: 2 file",exact=False)).to_be_visible()
    assert not posts
    invalid=json.loads((HERE/"fixture-local.json").read_text());invalid["entries"][0]["gates"]={"safety":"PASS"};bad=root/"bad.json";bad.write_text(json.dumps(invalid))
    page.locator("#sapiensLocalImport").set_input_files(str(bad));expect(page.get_by_role("alert")).to_contain_text("scheda non valida")
    assert not posts
    expect(page.get_by_label("Titolo",exact=True)).to_have_value("Organizzare attività di prova")
    if shots:shots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(shots/"sapiens-local.png"),full_page=True)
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
    assert not any(v in posts[0] for v in ("SAPIENS","local_demo","Sintesi locale","aaaaaaa"))
    page.get_by_role("button",name="Carica esempio").click()
    expect(page.get_by_text("Inventario locale dichiarato:",exact=False)).to_have_count(0)
    page.get_by_label("Cerca riferimenti SAPIENS").fill("sintesi locale dimostrativa")
    expect(page.locator("#sapiensResults")).to_contain_text("NON_SO")
    b=evaluate();assert posts[0]==posts[1] and a["via_unica"]==b["via_unica"] and a["options"]==b["options"]
    assert a["metadata"]["audit"]["sequence"]==1 and b["metadata"]["audit"]["sequence"]==2
    assert len(posts)==2 and not external and not errors,(len(posts),external,errors)
    browser.close()
   with urlopen(url+"/v2/audit/verify") as q:assert json.load(q)["events"]==2
   print("SAPIENS E2E PASS: references, NON_SO, import consent, gate injection refused, byte-identical RC4 requests/results, audit and zero external requests")
  finally:proc.terminate();proc.communicate(timeout=10)
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for a in ["operational","studio","binary"]:p.add_argument("--"+a,type=Path,required=True)
 p.add_argument("--screenshots",type=Path);a=p.parse_args();run(a.operational.resolve(),a.studio.resolve(),a.binary.resolve(),a.screenshots)
