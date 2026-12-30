"""Generate a read-only synthetic demo. No Gradio, backend, or user input."""
import argparse
import html
import json
from pathlib import Path
from hf_demo.scenarios import SCENARIOS, evaluate_synthetic
from pensai import __version__

def esc(value):
    return html.escape(str(value), quote=True)

def build():
    if __version__ != "0.2.0rc4":
        raise RuntimeError("Serve il candidato RC4")
    sections = []
    for label in SCENARIOS:
        sample = evaluate_synthetic(label)
        result = sample["result"]
        meta, via = result["metadata"], result["via_unica"]
        if meta["rust_verification"] != "MATCHED" or meta["execution_authorized"] is not False:
            raise RuntimeError("Risultato non verificato")
        rows = []
        for option in result["options"]:
            value = "Esclusa / non valutabile" if option["score"] is None else format(option["score"], ".3f")
            why = "; ".join(option["exclusion_reasons"]) or "—"
            rows.append(f"<tr><th scope='row'>{esc(option['id'])}</th><td>{esc(value)}</td><td>{esc(why)}</td></tr>")
        sections.append(f"""<details><summary>{esc(label)}</summary><section>
<h2>{esc(via['status'].replace('_',' '))}</h2>
<p>Alternativa proposta: <strong>{esc(via['option_id'] or 'Nessuna')}</strong></p>
<table><thead><tr><th>Alternativa</th><th>Punteggio</th><th>Motivi di esclusione</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
<p class='note'>Verifica Python/Rust: MATCHED · autorizzazione automatica: no.</p>
<details><summary>Risultato JSON sintetico (generato durante il build)</summary><pre>{esc(json.dumps(result,ensure_ascii=False,indent=2))}</pre></details>
</section></details>""")
    return """<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>PENSAI MCDA RC4 — dimostrazione di risultati sintetici</title>
<style>
:root{color-scheme:light dark; font-family:system-ui,sans-serif;line-height:1.55}
body{max-width:52rem;margin:auto;padding:2rem 1rem}
h1{font-size:clamp(2rem,4vw,3rem);margin-bottom:.35rem}
p{max-width:65ch} details{border:1px solid #87939b;border-radius:.65rem;margin:.9rem 0;padding:.85rem 1rem}
summary{cursor:pointer;font-weight:650} summary:focus-visible{outline:2px solid #2b9282}
section{padding:.5rem 0} table{width:100%;border-collapse:collapse;text-align:left} td,th{padding:.55rem;border-bottom:1px solid #87939b}
pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.8rem} .note{font-size:.9rem} footer{border-top:1px solid #87939b;margin-top:1.5rem;padding-top:1rem}
</style></head><body><header><h1>PENSAI MCDA RC4</h1>
<p>Supporto decisionale multicriterio con controllo di sicurezza, etica e fattibilità.</p>
<p><strong>Dimostrazione statica:</strong> risultati precalcolati usando il motore RC4 e il suo controllo Rust su sei casi fittizi. Nessun calcolo in diretta e nessun dato accettato o trasmesso.</p></header><main>""" + ''.join(sections) + """</main><footer>PENSAI propone. L'essere umano decide. Versione sperimentale, non certificata per decisioni ad alto impatto.</footer></body></html>"""

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("destination",type=Path)
    p=parser.parse_args().destination
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(build(),encoding="utf-8")
    print("Generata demo statica con sei scenari verificati:",p)

if __name__=="__main__":
    main()
