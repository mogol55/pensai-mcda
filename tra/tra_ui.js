/* Local experimental overlay. No new endpoints, storage or network providers. */
let traInput=null,traReport=null,traError=null;
function clearTra(){traInput=null;traReport=null;traError=null;}
function loadTra(data,sha,start){
 const profile=TRA.load(data),d=TRA.draft(profile);
 if(start!==revision||running)return;
 if(!window.confirm("Importare il profilo sperimentale TRA? Sostituisce la bozza. Ricerca e costi sono dichiarati; nessun PASS, rischio, confidenza o evidenza viene importato."))return;
 state=blank();clearConnect();sampleMode=false;serial=0;altSerial=0;
 state.case={...d.case,priority:"",proposer_id:""};
 state.policy={version:"1.0.0",minimum_score:"0.4"};
 state.criteria=d.criteria.map(c=>freshCriterion({key:c.key,label:c.label,weight:String(c.weight),direction:c.direction,type:"unit",meaning_min:c.scale.meaning_min,meaning_max:c.scale.meaning_max}));
 state.alternatives=d.alternatives.map(a=>freshAlternative({id:a.id,name:a.name,values:Object.fromEntries(state.criteria.map(c=>[c.uid,a.values[c.key]===null?"":String(a.values[c.key])])),gates:a.gates,risk_level:"",confidence:"",evidence:[]}));
 traInput=profile;modified=true;step=0;furthest=0;refresh();
}
function euro(c){return c===null?"Ignoto":(c/100).toLocaleString("it-IT",{style:"currency",currency:"EUR"});}
const traReasons={OVER_BUDGET:"oltre budget",COST_UNKNOWN:"costo ignoto",BUDGET_UNKNOWN:"budget ignoto",EFFECTIVENESS_UNKNOWN:"efficacia ignota",SAFETY_UNKNOWN:"sicurezza ignota",ACCESSIBILITY_UNKNOWN:"accessibilità ignota",EFFECTIVENESS_BELOW_FLOOR:"efficacia sotto 0,60",SAFETY_BELOW_FLOOR:"sicurezza sotto 0,80",ACCESSIBILITY_BELOW_FLOOR:"inaccessibile"};
function renderTra(){
 const p=panel("PENSAI TRA · laboratorio",notice("Profilo facoltativo, sperimentale e non attestante. Ricerca delle risorse e delle soluzioni gratuite dichiarata dall’utente. Solo RC4 valuta; nessuna azione è autorizzata."));
 p.append(connectFile("Profilo TRA 1.0 (JSON)",loadTra,"traImport"),el("p","Budget/costi in centesimi di euro sullo stesso orizzonte; pesi e minimi fissi. Non importare dati personali. I controlli RC4 vanno compilati manualmente.","hint"));
 if(traInput){
  p.append(el("p","Profilo TRA attivo · budget "+euro(traInput.budget_cents),"notice"),el("p","Titolo, alternative, criteri, costi e giudizi fanno parte del profilo importato. Per cambiarli, modifica il JSON e reimporta; puoi compilare priorità bassa/media, soglia ≥ 0,40, ID, gate, rischio, confidenza ed evidenze.","hint"));
  for(const a of traInput.alternatives){let c=TRA.constraints(a,traInput.budget_cents);p.append(box("summary-row",el("span",a.name+" · "+euro(a.cost_cents)),tag([...c.failures,...c.unknowns].map(k=>traReasons[k]).join(", ")||"Nessuna esclusione TRA dichiarata","warn")));}
  p.append(button("Esci dal profilo TRA","small",()=>reset(false)));
 }
 return p;
}
function renderTraReview(){
 const p=panel("Preflight TRA",notice("Costi, ricerca e giudizi sono dichiarati. Le esclusioni TRA possono solo peggiorare i gate di sicurezza e fattibilità; non creano PASS."));
 try{
  const v=TRA.prepare(traInput,request());
  for(const x of v.notes)p.append(summaryRow(x.id,[...x.failures,...x.unknowns].map(k=>traReasons[k]).join(", ")||"Nessuna esclusione TRA"));
 }catch(e){p.append(notice(e.message,true));}
 return p;
}
function renderTraResult(r){
 const p=panel("Revisione del costo · TRA",notice("Suggerimento consultivo, non Via Unica. Il costo e le attestazioni non sono verificati. Nessuna azione è autorizzata."));
 if(!traReport){p.append(notice(traError||"Ricevuta TRA non disponibile; l’esito RC4 resta indipendente.",true));return p;}
 const a=traReport.advice;
 if(a.status==="HUMAN_REVIEW_COST_PREFERENCE"){
  p.append(el("p","Alternativa meno costosa da riesaminare: "+a.candidate_id),summaryRow("Risparmio dichiarato",euro(a.saved_cents)),summaryRow("Differenza SAW",pretty(a.score_gap)));
 }else p.append(el("p","Nessun suggerimento di sostituzione per costo."));
 p.append(el("p","La ricevuta contiene solo impronte e metadati. Non è una firma e non aggiunge informazioni all’audit RC4.","hint"),button("Esporta ricevuta TRA minima","small",()=>exportTra(r)));
 return p;
}
async function exportTra(r){
 try{
  const current=traReport; if(!current||result!==r)throw Error("Esito TRA non corrente.");
  const res=await fetch("/v2/audit/verify",{cache:"no-store"}),a=await res.json();
  if(!res.ok||!a.valid||a.events!==r.metadata.audit.sequence||a.head!==r.metadata.audit.head||result!==r||traReport!==current)throw Error("La testa dell’audit è cambiata; ricalcola il caso.");
  const blob=new Blob([JSON.stringify(current.receipt,null,2)+"\n"],{type:"application/json"}),u=URL.createObjectURL(blob),link=el("a");link.href=u;link.download="pensai-tra-"+r.metadata.request_id+".json";document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);
 }catch(e){fail(e.message||"Esportazione TRA non riuscita.");}
}
