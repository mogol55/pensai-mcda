"""Build separate Navigator overlay from unchanged Governance."""
import sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);here=Path(__file__).parent
base=src.read_text()
def replace(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
replace('<title>PENSAI GOVERNANCE LAB · RC4</title>','<title>PENSAI NAVIGATOR LAB · RC4</title>')
replace('HUB · GOVERNANCE LAB','HUB · NAVIGATOR LAB')
replace('hubHistory=null;clearSapiens();clearLogos();clearSTS();}','hubHistory=null;clearSapiens();clearLogos();clearSTS();clearNavigator();}')
replace('renderImportPanel(),renderSapiens(),renderLogos(),renderSTS(),renderGovernance(),renderPap(),renderHistory());','renderImportPanel(),renderSapiens(),renderLogos(),renderSTS(),renderGovernance(),renderNavigator(),renderPap(),renderHistory());')
replace('state=blank();render();health();',(here/'model.js').read_text()+'\n'+(here/'ui.js').read_text()+'\nstate=blank();render();health();')
dst.write_text(base)
