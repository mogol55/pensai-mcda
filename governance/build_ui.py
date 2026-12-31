"""Build separate read-only governance overlay from frozen LOGOS STS."""
import json,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);here=Path(__file__).parent
base=src.read_text()
def replace(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
def js(name):return json.dumps(json.loads((here/name).read_text()),ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
replace('<title>PENSAI LOGOS + STS LAB · RC4</title>','<title>PENSAI GOVERNANCE LAB · RC4</title>')
replace('HUB · LOGOS STS LAB','HUB · GOVERNANCE LAB')
replace('renderImportPanel(),renderSapiens(),renderLogos(),renderSTS(),renderPap(),renderHistory());','renderImportPanel(),renderSapiens(),renderLogos(),renderSTS(),renderGovernance(),renderPap(),renderHistory());')
replace('state=blank();render();health();','const GOV_CATALOG='+js('catalog.json')+';\nconst GOV_RISKS='+js('risks.json')+';\n'+(here/'ui.js').read_text()+'\nstate=blank();render();health();')
dst.write_text(base)
