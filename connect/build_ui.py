from pathlib import Path
import sys
base=Path(sys.argv[1]).read_text()
here=Path(__file__).parent
def rep(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
rep('<title>PENSAI STUDIO · RC4</title>','<title>PENSAI STUDIO CONNECT · RC4</title>')
rep('<span class="brand-small">STUDIO</span>','<span class="brand-small">STUDIO · CONNECT</span>')
rep('<div id="error" class="error"','<div id="connectBanner" class="notice warn" hidden></div><div id="error" class="error"')
rep('"use strict";\nconst $=','"use strict";\n'+(here/'connect.js').read_text()+'\nconst $=')
rep('function reset(sample=false){if(modified','function reset(sample=false){if(running)return;if(modified')
rep('state=blank();step=0;furthest=0;modified=false;sampleMode=sample;','state=blank();clearConnect();step=0;furthest=0;modified=false;sampleMode=sample;')
rep('nonempty(state.case.deadline,"la scadenza");token','nonempty(state.case.deadline,"la scadenza");if(!["LOW","MEDIUM","HIGH","CRITICAL"].includes(state.case.priority))throw Error("Scegli una priorità RC4.");token')
rep('$("sampleBanner").hidden=!sampleMode;','$("sampleBanner").hidden=!sampleMode;let cb=$("connectBanner");cb.hidden=!importInfo&&!dossierHashes.length;cb.textContent=(importInfo?"Bozza RISOLVO importata: riesamina dati, vincoli e scadenza. Nessun PASS importato; "+(importInfo.heuristic?"le stime euristiche sono rimaste ignote. ":"i giudizi importati restano dichiarati. ")+(importInfo.needsDeadline?"Scadenza originaria non ISO: inseriscila esplicitamente. ":""):"")+(dossierHashes.length?dossierSources.length+" fonti Browser non verificate. ":"")+"Solo pilot a basso rischio.";')
rep('options:[["LOW","Bassa"]','options:[["","Seleziona priorità RC4"],["LOW","Bassa"]')
rep('$("mainContent").append(panel("Il tuo caso decisionale",g));','$("mainContent").append(panel("Il tuo caso decisionale",g),renderImportPanel());')
rep('if(!a.evidence.length)es.append','const sl=sourceLinkControl(a,i);if(sl)es.append(sl);\n if(!a.evidence.length)es.append')
rep('$("mainContent").append(p);$("asideContent").append(side("Non compensazione"','$("mainContent").append(renderDossierPanel(),p);$("asideContent").append(side("Non compensazione"')
rep('audit.append(details);$("mainContent").append','audit.append(details,button("Esporta scheda esperienza minima","small",()=>exportCapsule(r)),el("p","JSON locale: stato, versione, riferimenti audit e hash di provenienza; senza testi, punteggi, URL o attestazioni. Importazione nell’archivio separato e volontaria.","hint"));$("mainContent").append')
rep('state=blank();render();health();',(here/'connect_ui.js').read_text()+'\nstate=blank();render();health();')
# Same-origin fetch stays exactly in existing evaluate()/health() paths.
Path(sys.argv[2]).write_text(base)
