"""Generate experimental overlay from unchanged, consolidated Hub."""
from pathlib import Path
import sys
base=Path(sys.argv[1]).read_text()
here=Path(__file__).parent
def rep(old,new):
 global base
 assert base.count(old)==1,(old,base.count(old))
 base=base.replace(old,new,1)
rep('<title>PENSAI HUB · RC4</title>','<title>PENSAI TRA LAB · RC4</title>')
rep('<span class="brand-small">HUB · 0.2.2</span>','<span class="brand-small">HUB · TRA LAB</span>')
rep('const $=id=>',(here/'tra.js').read_text()+'\nconst $=id=>')
rep('hubPap=null;hubHistory=null;}','hubPap=null;hubHistory=null;clearTra();}')
rep('result=null;clearError();if(step===4)render();','result=null;traReport=null;traError=null;clearError();if(step===4)render();')
rep('renderImportPanel(),renderPap(),renderHistory());','renderImportPanel(),renderTra(),renderPap(),renderHistory());')
rep('$("mainContent").append(p,q,act);','append($("mainContent"),p,q,traInput?renderTraReview():null,act);')
start=base.index('async function evaluate(){')
end=base.index('function explanation(',start)
base=base[:start]+'''async function evaluate(){
 if(running||!engineReady)return;clearError();
 const sent=revision;running=true;traReport=null;traError=null;render();
 try{
  const req=request(),session=traInput?await TRA.begin(traInput,req):null;
  if(sent!==revision)return;
  const resp=await fetch("/v2/decisions",{method:"POST",headers:{"Content-Type":"application/json"},body:session?session.body:JSON.stringify(req),cache:"no-store"});
  const raw=await resp.text(),out=JSON.parse(raw);if(sent!==revision)return;
  if(!resp.ok)throw Error("RC4 ha rifiutato la richiesta: "+(out.code||out.error||"errore")+(out.path?" · "+out.path:""));
  if(out.metadata?.software_version!=="0.2.0rc4"||out.metadata?.rust_verification!=="MATCHED"||out.metadata?.execution_authorized!==false||!out.metadata?.audit||!statusLabels[out.via_unica?.status])throw Error("Esito privo delle garanzie RC4 richieste. Non utilizzarlo.");
  if(session){
   try{const review=await session.accept(raw);if(sent!==revision)return;traReport=review;}
   catch(e){if(sent!==revision)return;traError=e.message||"Associazione TRA non verificabile.";}
  }
  result=out;
 }catch(e){if(sent===revision)fail(e.message||"Servizio non disponibile.");}
 finally{running=false;render();if(result)$("resultFocus")?.focus();}
}
'''+base[end:]
rep('audit.append(details,button("Esporta scheda esperienza minima"','audit.append(details);if(!traInput)audit.append(button("Esporta scheda esperienza minima"')
rep('$("mainContent").append(resultBox,ranking,acts,audit);','append($("mainContent"),resultBox,ranking,acts,audit,traInput?renderTraResult(r):null);')
rep('state=blank();render();health();',(here/'tra_ui.js').read_text()+'\nstate=blank();render();health();')
Path(sys.argv[2]).write_text(base)
