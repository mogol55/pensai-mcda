"""Produce a separate experimental overlay from unchanged LOGOS."""
import json,sys,hashlib
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);here=Path(__file__).parent
base=src.read_text()
def replace(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
raw=(here/'manifest.json').read_bytes()
m=json.dumps(json.loads(raw),ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
replace('<title>PENSAI LOGOS LAB · RC4</title>','<title>PENSAI LOGOS + STS LAB · RC4</title>')
replace('HUB · LOGOS LAB','HUB · LOGOS STS LAB')
replace('hubHistory=null;clearSapiens();clearLogos();}','hubHistory=null;clearSapiens();clearLogos();clearSTS();}')
replace('renderImportPanel(),renderSapiens(),renderLogos(),renderPap(),renderHistory());','renderImportPanel(),renderSapiens(),renderLogos(),renderSTS(),renderPap(),renderHistory());')
replace('state=blank();render();health();','const STS_MANIFEST='+m+';\nconst STS_MANIFEST_SHA="'+hashlib.sha256(raw).hexdigest()+'";\n'+(here/'model.js').read_text()+'\n'+(here/'ui.js').read_text()+'\nstate=blank();render();health();')
dst.write_text(base)
