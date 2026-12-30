/* Integration UI helpers; attaches to existing Studio state and API. */
let importInfo=null, dossierSources=[], dossierHashes=[];
function clearConnect(){importInfo=null;dossierSources=[];dossierHashes=[];}
function connectFile(label,handler,id){
 const n=el("label",label,"field");let f=el("input");f.type="file";f.accept=".json,application/json";f.id=id;f.setAttribute("aria-label",label);f.disabled=running;
 f.addEventListener("change",async()=>{const file=f.files?.[0];f.value="";if(!file)return;const start=revision;try{
  if(running)throw Error("Attendi la conclusione della valutazione.");
  if(file.size>1048576)throw Error("File troppo grande: massimo 1 MiB.");
  const bytes=await file.arrayBuffer(),raw=new TextDecoder("utf-8",{fatal:true}).decode(bytes);
  const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,"0")).join("");
  if(start!==revision||running)throw Error("Il caso è cambiato durante la lettura; ripeti l’importazione.");
  await handler(CONNECT.parse(raw),digest,start);
 }catch(e){fail(e.message||"Importazione rifiutata.");}});
 n.append(f);return n;
}
async function loadRisolvo(data,sha,start){
 const draft=CONNECT.risolvo(data);
 if(start!==revision||running)return;
 if(!window.confirm("Importare una nuova bozza RISOLVO? Usa solo dati fittizi o sperimentali a basso rischio, senza dati personali. I controlli e le valutazioni devono essere riesaminati; la bozza precedente sarà sostituita."))return;
 state=blank();clearConnect();sampleMode=false;serial=0;altSerial=0;
 state.case={title:draft.title,objective:draft.objective,deadline:draft.deadline,priority:"",proposer_id:""};
 state.criteria=draft.criteria.map(c=>freshCriterion(c));
 state.alternatives=draft.alternatives.map(a=>freshAlternative({id:a.id,name:a.name,values:Object.fromEntries(state.criteria.map(c=>[c.uid,a.values[c.key]])),gates:a.gates,risk_level:"",confidence:"",evidence:[]}));
 importInfo={sha,heuristic:draft.heuristic,needsDeadline:draft.needsDeadline,legacyNo:draft.alternatives.filter(a=>a.legacyFeasibility==="no").length};
 modified=true;step=0;furthest=0;refresh();
}
async function loadBrowser(data,sha,start){
 const records=CONNECT.browser(data);
 if(dossierHashes.includes(sha))throw Error("Dossier già caricato.");
 if(dossierHashes.length>=5)throw Error("Massimo 5 dossier per caso.");
 const mapped=await Promise.all(records.map(async x=>({...x,source_id:"WEB_"+(await CONNECT.digest(x.url)).slice(0,32)})));
 if(start!==revision||running)throw Error("Il caso è cambiato; ripeti l’importazione.");
 const seen=new Map(dossierSources.map(x=>[x.source_id,x.url]));const fresh=[];
 for(const a of mapped){if(seen.has(a.source_id)){if(seen.get(a.source_id)!==a.url)throw Error("Collisione ID fonte.");continue;}seen.set(a.source_id,a.url);fresh.push(a);}
 if(dossierSources.length+fresh.length>100)throw Error("Massimo 100 fonti per caso.");
 dossierHashes.push(sha);dossierSources.push(...fresh);changedRender();
}
function renderImportPanel(){
 const panelUI=panel("Importa da PENSAI CONNECT",notice("Solo file JSON locali. Non caricare dati personali. Nessun contenuto viene inviato o valutato automaticamente."));
 panelUI.append(connectFile("Risultato RISOLVO 2.2 (JSON)",loadRisolvo,"risolvoImport"),el("p","Titolo, obiettivo, scadenza, criteri, pesi e giudizi dichiarati diventano una bozza. Sono escluse le stime euristiche; rischio, confidenza, soglia e priorità RC4 restano da dichiarare.","hint"),box("divider"),connectFile("Dossier Browser 1.1.1 (JSON)",loadBrowser,"browserImport"),el("p",dossierSources.length+" fonti da verificare · "+dossierHashes.length+" dossier. I testi delle pagine non vengono importati nel motore.","hint"));
 if(importInfo)panelUI.append(el("p","Origine RISOLVO SHA-256: "+importInfo.sha,"mono"));
 return panelUI;
}
function renderDossierPanel(){
 let p=panel("Fonti Browser non verificate",notice("Nessuna fonte acquisita certifica verità, pertinenza o indipendenza. Scegli una fonte da collegare e compila manualmente il revisore, l’esito e l’attestazione, solo se verificati.",true));
 p.append(connectFile("Importa dossier Browser (JSON)",loadBrowser,"browserImportChecks"));
 if(!dossierSources.length){p.append(el("p","Nessuna fonte importata.","empty"));return p;}
 const details=el("details",null,"detailbox");details.append(el("summary","Elenco "+dossierSources.length+" fonti da verificare"));
 dossierSources.forEach(x=>{let entry=box("item",el("strong",x.title||x.host),el("p",x.url,"mono"),el("p",x.retrieved_at+" · HTTP "+x.http_status,"hint"),el("p",x.source_id,"mono"));details.append(entry);});p.append(details);
 return p;
}
function sourceLinkControl(a,i){
 if(!dossierSources.length)return null;
 const n=box("subsection"),g=box("fields");const sel=el("select");sel.setAttribute("aria-label","Fonte Browser alternativa "+(i+1));let empty=el("option","Seleziona fonte da verificare");empty.value="";sel.append(empty);
 dossierSources.forEach(x=>{let o=el("option",x.host+" · "+x.source_id.slice(0,14));o.value=x.source_id;sel.append(o);});
 let l=el("label","Collega una fonte Browser","field");l.append(sel);g.append(l);
 g.append(button("Collega come non verificata","small",()=>{const id=sel.value;if(!id){fail("Seleziona una fonte.");return;}if(a.evidence.length>=30){fail("Massimo 30 evidenze per alternativa.");return;}if(a.evidence.some(x=>x.source_id.toLowerCase()===id.toLowerCase())){fail("Fonte già collegata.");return;}a.evidence.push({source_id:id,reviewer_id:"",outcome:"UNDETERMINED",independent_attestation:false});changedRender();},{"aria-label":"Collega fonte Browser alternativa "+(i+1)}));n.append(g);return n;
}
async function exportCapsule(r){
 try{
  if(result!==r)throw Error("Esito non più corrente.");
  const res=await fetch("/v2/audit/verify",{cache:"no-store"}),a=await res.json();
  if(!res.ok||!a.valid||a.events!==r.metadata.audit.sequence||a.head!==r.metadata.audit.head||result!==r)throw Error("La testa dell’audit è cambiata o non è valida. Ricalcola il caso prima dell’esportazione.");
  const cap=await CONNECT.envelope(r,{risolvo_sha256:importInfo?.sha??null,browser_sha256:dossierHashes});
  if(result!==r)return;
  const blob=new Blob([JSON.stringify(cap,null,2)+"\n"],{type:"application/json"}),u=URL.createObjectURL(blob),link=el("a");link.href=u;link.download="pensai-experience-"+cap.payload.request_id+".json";document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);
 }catch(e){fail(e.message||"Esportazione non riuscita.");}
}
