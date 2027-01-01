"""E2E browser: go through the actual governed local HTTP service and UI."""
import os
import sys
import tempfile
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pensai.http import make_server
from pensai.audit import verify

with tempfile.TemporaryDirectory() as td:
    audit=Path(td)/"ui.sqlite3"
    server=make_server("127.0.0.1",0,audit)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        with sync_playwright() as p:
            args={"headless":True}
            if os.environ.get("CHROMIUM_EXECUTABLE"):args["executable_path"]=os.environ["CHROMIUM_EXECUTABLE"]
            browser=p.chromium.launch(**args)
            page=browser.new_page()
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.get_by_role("button",name="Carica esempio").click()
            def evaluate(expected):
                page.get_by_role("button",name="Valuta con governance").click()
                expect(page.locator("#status")).to_contain_text(expected)
                expect(page.locator("#results")).to_be_visible()
            evaluate("Alternativa B")
            expect(page.locator("#audit")).to_contain_text("evento 1")
            safety=page.get_by_role("combobox",name="Sicurezza",exact=True)
            expect(safety).to_have_count(2)
            safety.nth(1).select_option("FAIL")
            expect(page.locator("#results")).to_be_hidden()
            evaluate("Alternativa A")
            expect(page.locator("#excluded")).to_contain_text("safety: FAIL")
            safety.nth(0).select_option("UNKNOWN")
            evaluate("Astensione")
            page.get_by_role("button",name="Carica esempio").click()
            risk=page.get_by_role("spinbutton",name="Rischio residuo dichiarato (>0 e ≤1)",exact=True)
            risk.nth(1).fill("0")
            page.get_by_role("button",name="Valuta con governance").click()
            expect(page.locator("#error")).to_contain_text("maggiore di zero")
            expect(page.locator("#results")).to_be_hidden()
            risk.nth(1).fill("0.001")
            minim=page.get_by_role("combobox",name="Minimizzazione del rischio residuo",exact=True)
            expect(minim).to_have_count(2)
            minim.nth(1).select_option("FAIL")
            evaluate("Alternativa A")
            expect(page.locator("#excluded")).to_contain_text("risk_minimization: FAIL")
            page.get_by_role("button",name="Verifica audit").click()
            expect(page.locator("#verifyResult")).to_contain_text("4 eventi")
            browser.close()
        assert verify(audit)["events"]==4
        print("E2E UI: proposta, veto, astensione, zero non ammesso, veto minimizzazione e audit 4 eventi OK")
    finally:
        server.shutdown(); server.server_close(); thread.join(timeout=3)
