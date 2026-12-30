"""Build LOGOS overlay without modifying SAPIENS or RC4."""
import json,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);here=Path(__file__).parent
base=src.read_text()
def replace(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
cat=json.dumps(json.loads((here/'catalog.json').read_text()),ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
replace('<title>PENSAI SAPIENS LAB · RC4</title>','<title>PENSAI LOGOS LAB · RC4</title>')
replace('HUB · SAPIENS LAB','HUB · LOGOS LAB')
replace('hubHistory=null;clearSapiens();}','hubHistory=null;clearSapiens();clearLogos();}')
replace('renderImportPanel(),renderSapiens(),renderPap(),renderHistory());','renderImportPanel(),renderSapiens(),renderLogos(),renderPap(),renderHistory());')
replace('state=blank();render();health();','const LOGOS_CATALOG='+cat+';\n'+(here/'logos.js').read_text()+'\n'+(here/'logos_ui.js').read_text()+'\nstate=blank();render();health();')
dst.write_text(base)
