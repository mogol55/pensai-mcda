"""Compose unchanged TRA logic with the latest consultative Navigator overlay."""
import sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);here=Path(__file__).parent
tra=here.parent/"tra"
base=src.read_text()
reference=(tra/"ui.html").read_text()
def replace(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
replace('<title>PENSAI NAVIGATOR LAB · RC4</title>','<title>PENSAI UNIFICATO 1.0 · RC4</title>')
replace('HUB · NAVIGATOR LAB','UNIFICATO · 1.0 PILOT')
replace('const $=id=>',(tra/'tra.js').read_text()+'\nconst $=id=>')
replace('hubPap=null;hubHistory=null;clearSapiens();clearLogos();clearSTS();clearNavigator();}','hubPap=null;hubHistory=null;clearSapiens();clearLogos();clearSTS();clearNavigator();clearTra();}')
replace('result=null;clearError();if(step===4)render();','result=null;traReport=null;traError=null;clearError();if(step===4)render();')
replace('renderImportPanel(),renderSapiens(),renderLogos(),renderSTS(),renderGovernance(),renderNavigator(),renderPap(),renderHistory());','renderImportPanel(),renderTra(),renderSapiens(),renderLogos(),renderSTS(),renderGovernance(),renderNavigator(),renderPap(),renderHistory());')
replace('$("mainContent").append(p,q,act);','append($("mainContent"),p,q,traInput?renderTraReview():null,act);')
a=base.index('async function evaluate(){');b=base.index('function explanation(',a)
x=reference.index('async function evaluate(){');y=reference.index('function explanation(',x)
base=base[:a]+reference[x:y]+base[b:]
replace('audit.append(details,button("Esporta scheda esperienza minima"','audit.append(details);if(!traInput)audit.append(button("Esporta scheda esperienza minima"')
replace('$("mainContent").append(resultBox,ranking,acts,audit);','append($("mainContent"),resultBox,ranking,acts,audit,traInput?renderTraResult(r):null);')
replace('state=blank();render();health();',(tra/'tra_ui.js').read_text()+'\nstate=blank();render();health();')
dst.write_text(base)
