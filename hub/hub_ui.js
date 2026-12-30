/* Overlay-only integration, no additional network calls. */
let hubPap=null, hubHistory=null;
const hubLabels={MANUAL:"Manuale",RISOLVO:"RISOLVO 2.2",WORKER:"Worker RISOLVO 2.2",ORCHESTRATOR:"Orchestrator 1.3",LAYER:"Layer 1.0",FOUNDATION:"Foundation 0.1",CORE_UNICO:"Core Unico 1.0"};
async function loadDraft(draft,sha,start){
 if(start!==revision||running)return;
 if(!window.confirm("Importare una nuova bozza "+hubLabels[draft.source]+"? Solo casi fittizi o sperimentali a basso rischio e senza dati personali. I dati e i vincoli devono essere riesaminati; nessun PASS o autorizzazione è importato. La bozza precedente sarà sostituita."))return;
 state=blank();clearConnect();sampleMode=false;serial=0;altSerial=0;
 state.case={title:draft.title,objective:draft.objective,deadline:draft.deadline,priority:"",proposer_id:""};
 state.criteria=draft.criteria.map(c=>freshCriterion(c));
 state.alternatives=draft.alternatives.map(a=>freshAlternative({id:a.id,name:a.name,values:Object.fromEntries(state.criteria.map(c=>[c.uid,a.values[c.key]??""])),gates:a.gates,risk_level:"",confidence:"",evidence:[]}));
 importInfo={source:draft.source,sha,heuristic:draft.heuristic,needsDeadline:draft.needsDeadline,legacyNo:draft.legacyNo??draft.alternatives.filter(a=>a.legacyFeasibility==="no").length,info:draft.info||""};
 modified=true;step=0;furthest=0;refresh();
}
const hubImport=adapter=>async(data,sha,start)=>loadDraft(await adapter(data),sha,start);
async function loadPap(data,sha,start){
 const report=HUB.pap(data);
 if(revision!==start||running)return;
 if(!window.confirm("Collegare questo controllo procedurale PAP al caso corrente? La corrispondenza del caso è dichiarata da te. I pacchetti non dimostrano verità, sicurezza o ammissibilità."))return;
 hubPap={...report,sha};changedRender();
}
async function loadHistory(data,sha,start){
 const report=await HUB.history(data);
 if(revision!==start||running)return;
 if(!window.confirm("Importare la sintesi storica? Sono conteggi dichiarati e non autenticati, senza testi o dati del caso. Non aggiornano RC4 e non autorizzano azioni. La sintesi precedente sarà sostituita."))return;
 hubHistory=report;changedRender();
}
function renderHubSources(){
 const detail=el("details",null,"detailbox");
 detail.append(el("summary","Altri componenti PENSAI"));
 for(const [label,adapter,id] of [["Registrazione Worker RISOLVO (JSON)",HUB.worker,"workerImport"],["Risultato Orchestrator 1.3 (JSON)",HUB.orchestrator,"orchestratorImport"],["Risultato Layer 1.0 (JSON)",HUB.layer,"layerImport"],["Risultato Foundation 0.1 (JSON)",HUB.foundation,"foundationImport"],["Input Core Unico 1.0 (JSON)",HUB.coreUnico,"coreImport"]])detail.append(connectFile(label,hubImport(adapter),id));
 detail.append(el("p","Gli import sono alternativi: sostituiscono la bozza, non fondono classifiche. I punteggi non equivalgono a verifiche. Solo RC4 produce l’esito corrente.","hint"));
 return detail;
}
function renderPap(){
 const p=panel("Protocollo interlayer PAP",notice("Controllo strutturale L0–L5: dipendenze, revisioni e stati. Non è un gate RC4 né prova di ammissibilità."));
 p.append(connectFile("Pacchetto o raccolta PAP 1.0 (JSON)",loadPap,"papImport"),el("p","La raccolta usa {packets:[…]} in ordine di emissione. Se collegata e incompleta, blocca l’invio in Studio fino alla revisione o rimozione esplicita.","hint"));
 if(hubPap){
  p.append(el("p",hubPap.status==="STRUCTURALLY_READY"?"Preflight strutturale pronto (non attestato).":"REVIEW_REQUIRED — invio RC4 sospeso in Studio.","notice "+(hubPap.status==="REVIEW_REQUIRED"?"warn":"")));
  for(const x of hubPap.rows)p.append(box("summary-row",el("span",x.layer+" · rev. "+x.revision),tag(x.status,x.status==="READY"?"good":"warn")));
  p.append(button("Rimuovi controllo PAP","small",()=>{if(!window.confirm("Rimuovere il controllo PAP? Il caso resta sottoposto a tutti i gate RC4."))return;hubPap=null;changedRender();}));
 }
 return p;
}
function renderHistory(){
 const p=panel("Memoria storica · sola sintesi",notice("Carica un inventario minimizzato generato dalla CLI Hub. Nessuna decisione storica, nota, ricompensa o lezione apprende o modifica il motore."));
 p.append(connectFile("Inventario storico 0.2 (JSON)",loadHistory,"historyImport"));
 if(hubHistory){
  for(const [k,label] of [["decisions","Decisioni storiche"],["test_runs","Sessioni di test"],["reward_events","Eventi di feedback/reward"],["lessons_learned","Lezioni dichiarate"]])p.append(box("summary-row",el("span",label),el("strong",hubHistory.counts[k])));
  p.append(el("p","SHA-256 sorgente: "+hubHistory.source_sha256,"mono"),el("p","Conteggi non autenticati; nessun dato storico entra in RC4.","hint"));
 }
 return p;
}
