from pathlib import Path
import sys
base=Path(sys.argv[1]).read_text()
here=Path(__file__).parent
def rep(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
rep('<title>PENSAI STUDIO CONNECT · RC4</title>','<title>PENSAI HUB · RC4</title>')
rep('<span class="brand-small">STUDIO · CONNECT</span>','<span class="brand-small">HUB · 0.2.2</span>')
rep('const $=id=>', (here/'hub.js').read_text()+'\nconst $=id=>')
rep('let importInfo=null, dossierSources=[], dossierHashes=[];', 'let importInfo=null, dossierSources=[], dossierHashes=[];')
rep('function clearConnect(){importInfo=null;dossierSources=[];dossierHashes=[];}','function clearConnect(){importInfo=null;dossierSources=[];dossierHashes=[];hubPap=null;hubHistory=null;}')
start=base.index('async function loadRisolvo(');end=base.index('async function loadBrowser(',start)
base=base[:start]+'async function loadRisolvo(data,sha,start){return loadDraft({...CONNECT.risolvo(data),source:"RISOLVO"},sha,start);}\n'+base[end:]
rep('if(importInfo)panelUI.append(el("p","Origine RISOLVO SHA-256: "+importInfo.sha,"mono"));','panelUI.append(renderHubSources());if(importInfo)panelUI.append(el("p","Origine "+hubLabels[importInfo.source]+" SHA-256: "+importInfo.sha,"mono"));')
rep('panel("Importa da PENSAI CONNECT"','panel("Importa da PENSAI HUB"')
rep('$("mainContent").append(panel("Il tuo caso decisionale",g),renderImportPanel());','$("mainContent").append(panel("Il tuo caso decisionale",g),renderImportPanel(),renderPap(),renderHistory());')
rep('cb.hidden=!importInfo&&!dossierHashes.length;cb.textContent=(importInfo?"Bozza RISOLVO importata:','cb.hidden=!importInfo&&!dossierHashes.length&&!hubPap;cb.textContent=(importInfo?"Bozza "+hubLabels[importInfo.source]+" importata:')
rep('+"Solo pilot a basso rischio.";','+(importInfo?.info?importInfo.info+" ":"")+(hubPap?(hubPap.status==="STRUCTURALLY_READY"?"PAP strutturalmente pronto (non attestato). ":"PAP REVIEW_REQUIRED: invio sospeso. "):"")+"Solo pilot a basso rischio.";')
# Enforce attached preflight at the request boundary (before any POST).
rep('function request(){for(let i=0;i<4;i++)validatePhase(i);','function request(){if(hubPap&&hubPap.status!=="STRUCTURALLY_READY")throw Error("PAP REVIEW_REQUIRED: completa o rimuovi esplicitamente il controllo procedurale.");for(let i=0;i<4;i++)validatePhase(i);')
rep('b.disabled=running||!engineReady;act.append(b);','b.disabled=running||!engineReady||!!(hubPap&&hubPap.status!=="STRUCTURALLY_READY");act.append(b);if(hubPap&&hubPap.status!=="STRUCTURALLY_READY")act.append(notice("PAP REVIEW_REQUIRED: torna al problema e rivedi il controllo prima dell’invio.",true));')
rep('const cap=await CONNECT.envelope(r,{risolvo_sha256:importInfo?.sha??null,browser_sha256:dossierHashes});','const legacy=(!importInfo||importInfo.source==="RISOLVO")&&!hubPap;const cap=legacy?await CONNECT.envelope(r,{risolvo_sha256:importInfo?.sha??null,browser_sha256:dossierHashes}):await HUB.capsule(r,{source:importInfo?.source??"MANUAL",source_sha256:importInfo?.sha??null,pap_sha256:hubPap?.sha??null,browser_sha256:dossierHashes});')
rep('state=blank();render();health();',(here/'hub_ui.js').read_text()+'\nstate=blank();render();health();')
Path(sys.argv[2]).write_text(base)
