"""Generate laboratory UI; never edit the source Hub HTML."""
import json,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);here=Path(__file__).parent
base=src.read_text()
def replace(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
catalog=json.dumps(json.loads((here/'catalog.json').read_text()),ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
replace('<title>PENSAI HUB · RC4</title>','<title>PENSAI SAPIENS LAB · RC4</title>')
replace('<span class="brand-small">HUB · 0.2.2</span>','<span class="brand-small">HUB · SAPIENS LAB</span>')
replace('hubPap=null;hubHistory=null;}','hubPap=null;hubHistory=null;clearSapiens();}')
replace('renderImportPanel(),renderPap(),renderHistory());','renderImportPanel(),renderSapiens(),renderPap(),renderHistory());')
report=json.dumps(json.loads((here/'validation/observations.json').read_text()),ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
replace('state=blank();render();health();','const SAPIENS_CATALOG='+catalog+';\n'+(here/'sapiens.js').read_text()+'\n'+(here/'sapiens_ui.js').read_text()+'\nconst SAPIENS_VALIDATION_REPORT='+report+';\n'+(here/'validation/review.js').read_text()+'\n'+(here/'validation/review_ui.js').read_text()+'\nstate=blank();render();health();')
dst.write_text(base)
