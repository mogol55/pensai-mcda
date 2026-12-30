"""E2E: verify Studio with the unchanged RC4 runtime, using a fresh temporary audit."""
import argparse, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright, expect
import hashlib, json
from contextlib import contextmanager

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        return s.getsockname()[1]

def run(source, studio, binary, screenshots=None):
    with tempfile.TemporaryDirectory(prefix="studio-e2e-") as tmp:
        tmp=Path(tmp);op=tmp/"operational"
        shutil.copytree(source,op,ignore=shutil.ignore_patterns("target","__pycache__","*.sqlite3","*.sqlite3-*","*.pyc"))
        before={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()}
        shutil.copyfile(studio,op/"pensai_app/ui.html")
        after={str(p.relative_to(op)):sha(p) for p in op.rglob("*") if p.is_file()}
        assert before.keys()==after.keys()
        assert {k for k in before if before[k]!=after[k]}=={"pensai_app/ui.html"}
        print("Provenienza: soltanto ui.html sostituito nella copia temporanea",flush=True)
        port=free_port();url=f"http://127.0.0.1:{port}";audit=tmp/"audit.sqlite3"
        env={**os.environ,"PENSAI_REQUIRE_RUST":"1","PENSAI_RUST_BIN":str(binary.resolve()),"PYTHONDONTWRITEBYTECODE":"1"}
        env.pop("PENSAI_API_TOKEN",None)
        proc=subprocess.Popen([sys.executable,"-m","pensai","--audit",str(audit),"serve","--host","127.0.0.1","--port",str(port)],cwd=op,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            for _ in range(60):
                try:
                    with urlopen(url+"/health",timeout=1) as r:
                        assert json.load(r)["software_version"]=="0.2.0rc4";break
                except OSError: time.sleep(.15)
            else: raise RuntimeError("RC4 non raggiungibile")
            with sync_playwright() as pw:
                args={"headless":True}
                if os.environ.get("CHROMIUM_PATH"):args["executable_path"]=os.environ["CHROMIUM_PATH"]
                browser=pw.chromium.launch(**args)
                page=browser.new_page(viewport={"width":1440,"height":920},device_scale_factor=1)
                errors=[]
                page.on("pageerror",lambda e: errors.append(str(e)))
                page.goto(url+"/");expect(page.get_by_text("RC4 online")).to_be_visible()
                expect(page.get_by_role("heading",name="Definisci il problema")).to_be_visible()
                expect(page.locator("#sampleBanner")).to_be_hidden()
                if screenshots:
                    screenshots.mkdir(parents=True,exist_ok=True)
                    page.screenshot(path=str(screenshots/"problem.png"),full_page=True)
                page.get_by_role("button",name="Continua").click()
                expect(page.get_by_role("alert")).to_contain_text("titolo")
                page.get_by_role("button",name="Carica esempio").click()
                expect(page.get_by_label("Titolo",exact=True)).to_have_value("Organizzare attività di prova")
                expect(page.locator("#sampleBanner")).to_be_visible()
                page.get_by_role("button",name="Continua").click()
                expect(page.get_by_role("heading",name="Definisci come confrontare")).to_be_visible()
                if screenshots:page.screenshot(path=str(screenshots/"criteria.png"),full_page=True)
                page.get_by_role("button",name="Continua").click()
                expect(page.get_by_role("heading",name="Descrivi le alternative")).to_be_visible()
                if screenshots:page.screenshot(path=str(screenshots/"alternatives.png"),full_page=True)
                page.get_by_role("button",name="Continua").click()
                expect(page.get_by_role("heading",name="Verifica le condizioni")).to_be_visible()
                if screenshots:page.screenshot(path=str(screenshots/"gates.png"),full_page=True)
                page.get_by_role("button",name="Continua").click()
                def evaluate(expected, winner=None):
                    with page.expect_response(lambda r:r.url.endswith("/v2/decisions") and r.request.method=="POST") as response:
                        page.get_by_role("button",name="Valuta con governance").click()
                    response=response.value;assert response.status==200,response.text()
                    r=response.json();v=r["via_unica"];m=r["metadata"]
                    assert v["status"]==expected and v["option_id"]==winner,(v,expected,winner)
                    assert m["rust_verification"]=="MATCHED" and m["execution_authorized"] is False
                    expect(page.locator("#resultFocus")).to_be_visible()
                    return r
                r=evaluate("RACCOMANDAZIONE","B")
                assert abs(r["via_unica"]["score"]-.9091666666666666)<1e-12
                assert r["metadata"]["audit"]["sequence"]==1
                page.get_by_text("Come si forma il punteggio",exact=True).click()
                expect(page.locator("#scoreBreakdown")).to_have_attribute("open", "")
                expect(page.locator("#scoreBreakdown th").last).to_have_text("Contributo")
                expect(page.locator("#scoreBreakdown tbody tr")).to_have_count(len(r["diagnostic"]["ranking"][0]["details"]))
                expect(page.locator("#scoreBreakdown tbody tr").first).to_be_visible()
                expect(page.get_by_role("heading",name="Esito della valutazione")).to_be_visible()
                page.get_by_text("Come si forma il punteggio",exact=True).click()
                if screenshots:page.screenshot(path=str(screenshots/"result.png"),full_page=True)
                page.get_by_role("button",name="Fase 4: Controlli").click()
                page.get_by_label("Sicurezza alternativa 2",exact=True).select_option("FAIL")
                page.get_by_role("button",name="Fase 5: Esito").click()
                expect(page.get_by_role("button",name="Valuta con governance")).to_be_visible()
                r=evaluate("RACCOMANDAZIONE","A")
                assert next(x for x in r["options"] if x["id"]=="B")["score"] is None
                if screenshots:page.screenshot(path=str(screenshots/"veto.png"),full_page=True)
                page.get_by_role("button",name="Fase 4: Controlli").click()
                for n in range(1,4):page.get_by_label(f"Sicurezza alternativa {n}",exact=True).select_option("UNKNOWN")
                page.get_by_role("button",name="Fase 5: Esito").click();r=evaluate("ASTENSIONE")
                page.get_by_role("button",name="Verifica integrità audit").click()
                expect(page.locator("#verifyResult")).to_contain_text("Catena integra: 3 eventi")
                if screenshots:page.screenshot(path=str(screenshots/"abstention.png"),full_page=True)
                # Critical priority / high risk explicitly demands human review.
                page.on("dialog",lambda dialog:dialog.accept())
                page.get_by_role("button",name="Carica esempio").click()
                page.get_by_role("button",name="Fase 4: Controlli").click()
                page.get_by_label("Rischio alternativa 2",exact=True).fill("0.9")
                page.get_by_role("button",name="Fase 5: Esito").click();r=evaluate("APPROVAZIONE_UMANA_RICHIESTA","B")
                assert "RISK_GT_0_7" in r["via_unica"]["review_triggers"]
                # Blank new case remains blank: no synthetic PASS, no fabricated evidence.
                page.get_by_role("button",name="Nuovo caso").click()
                expect(page.get_by_label("Titolo",exact=True)).to_have_value("")
                expect(page.locator("#sampleBanner")).to_be_hidden()
                # Complete manually with one measured criterion.
                page.get_by_label("Titolo",exact=True).fill("Caso fittizio manuale")
                page.get_by_label("Obiettivo",exact=True).fill("Sperimentare la compilazione senza attestazioni.")
                page.get_by_label("Scadenza",exact=True).fill("2027-01-31")
                page.get_by_label("ID pseudonimo proponente",exact=True).fill("DEMO_TEST")
                page.get_by_role("button",name="Continua").click()
                page.get_by_label("Soglia minima (0–1)",exact=True).fill("0.65")
                page.get_by_label("Nome criterio 1",exact=True).fill("Tempo")
                page.get_by_label("Peso criterio 1",exact=True).fill("1")
                page.get_by_label("Direzione criterio 1",exact=True).select_option("cost")
                page.get_by_label("Scala criterio 1",exact=True).select_option("measured")
                page.get_by_label("Minimo criterio 1",exact=True).fill("0")
                page.get_by_label("Massimo criterio 1",exact=True).fill("60")
                page.get_by_label("Unità criterio 1",exact=True).fill("min")
                page.get_by_role("button",name="Continua").click()
                page.get_by_label("Nome alternativa 1",exact=True).fill("A prova")
                page.get_by_label("Nome alternativa 2",exact=True).fill("B prova")
                page.get_by_label("Tempo alternativa 1",exact=True).fill("15")
                # Leave second rating unknown (must map to null).
                page.get_by_role("button",name="Continua").click()
                expect(page.get_by_label("Sicurezza alternativa 1",exact=True)).to_have_value("UNKNOWN")
                expect(page.get_by_label("Rischio alternativa 1",exact=True)).to_have_value("")
                page.get_by_role("button",name="Continua").click();r=evaluate("ASTENSIONE")
                assert all(not x["eligible"] for x in r["options"])
                assert r["options"][1]["ratings"]["criterio_1"] is None
                assert r["options"][0]["gates"]["evidence"]=="UNKNOWN"
                # Mobile layout.
                mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1,is_mobile=True,has_touch=True)
                mobile.goto(url+"/");expect(mobile.get_by_text("RC4 online")).to_be_visible()
                assert mobile.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                if screenshots:mobile.screenshot(path=str(screenshots/"mobile.png"),full_page=True)
                browser.close()
                assert not errors,errors
                with urlopen(url+"/v2/audit/verify",timeout=5) as response:
                    final=json.load(response)
                assert final["valid"] and final["events"]==5
                print("E2E STUDIO: proposta, veto, astensione, rischio, nuovo caso ignoto, mobile, audit 5 eventi; RC4 invariato",flush=True)
        finally:
            proc.terminate();proc.communicate(timeout=10)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--operational",type=Path,required=True)
    p.add_argument("--studio",type=Path,required=True)
    p.add_argument("--binary",type=Path,required=True)
    p.add_argument("--screenshots",type=Path)
    a=p.parse_args()
    run(a.operational.resolve(),a.studio.resolve(),a.binary.resolve(),a.screenshots)
