/* PENSAI HUB 0.2 — file-based, untrusted adapters. Only RC4 scores decisions. */
const HUB=(()=>{
"use strict";
const C=typeof CONNECT!=="undefined"?CONNECT:require("../connect/connect.js");
const types=["MANUAL","RISOLVO","WORKER","ORCHESTRATOR","LAYER","FOUNDATION","CORE_UNICO"];
const gateKeys=["logic","ethics","safety","feasibility","uncertainty","revisability"];
const hex=v=>typeof v==="string"&&v.length===64&&/^[a-f0-9]{64}$/.test(v);
const token=v=>typeof v==="string"&&/^[A-Za-z][A-Za-z0-9_-]{0,39}$/.test(v);
const obj=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const req=(x,m)=>{if(!x)throw Error(m)};
const unit=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0&&v<=1;
const iso=v=>typeof v==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&Number.isFinite(Date.parse(v+"T00:00:00Z"))&&new Date(v+"T00:00:00Z").toISOString().slice(0,10)===v;
const safe=(v,n)=>{req(typeof v==="string"&&v.trim()&&v.length<=n&&C.noBidi(v)&&!/[\x00-\x1f\x7f]|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b|\bIT\d{2}[A-Z]\d{10}[A-Z0-9]{12}\b/i.test(v),"Testo mancante, non valido o identificativo; usa un caso sintetico.");return v.trim()};
const keys=(v,ks)=>obj(v)&&Object.keys(v).length===ks.length&&ks.every(k=>Object.hasOwn(v,k));
function criteria(weights,labels){
 req(obj(weights)&&Object.keys(weights).length>=1&&Object.keys(weights).length<=20,"Da 1 a 20 criteri richiesti.");
 const ks=Object.keys(weights);
 req(ks.every(k=>token(k)&&unit(weights[k]))&&Math.abs(ks.reduce((s,k)=>s+weights[k],0)-1)<1e-6,"Pesi o chiavi non validi.");
 return ks.map(k=>({key:k,label:labels?.[k]||k,weight:String(weights[k]),direction:"benefit",type:"unit",meaning_min:"Giudizio dichiarato minimo",meaning_max:"Giudizio dichiarato massimo"}));
}
function makeDraft(n,cs,options,label,info){
 req(obj(n)&&Array.isArray(options)&&options.length>=2&&options.length<=20,"Caso incompleto: 2–20 alternative.");
 const ids=new Set();
 const alts=options.map(x=>{
  req(obj(x)&&token(x.id)&&!ids.has(x.id),"ID alternativo non valido o duplicato.");ids.add(x.id);
  return {id:x.id,name:safe(x.name,180),values:Object.fromEntries(cs.map(c=>[c.key,unit(x.values?.[c.key])?String(x.values[c.key]):""])),gates:Object.fromEntries(gateKeys.map(k=>[k,x.blocked&&k==="logic"?"FAIL":"UNKNOWN"])),legacyNo:!!x.blocked};
 });
 return {title:safe(n.title,500),objective:safe(n.objective,500),deadline:iso(n.deadline)?n.deadline:"",needsDeadline:!iso(n.deadline),criteria:cs,alternatives:alts,heuristic:alts.some(x=>Object.values(x.values).some(v=>v==="")),source:label,info,legacyNo:alts.filter(x=>x.legacyNo).length};
}
function orchestrator(data){
 const m=data?.metadata,n=data?.normalized_state;
 req(obj(m)&&m.contract_version==="1.0.0"&&m.software_version==="1.3.0"&&m.algorithm_version==="PENSAI_RISOLVO_2.1"&&m.engine==="deterministic_rules","Atteso risultato Orchestrator 1.3.0 (contratto 1.0).");
 req(obj(n)&&n.domain==="generale"&&n.priority!=="critica"&&unit(n.risk_level)&&n.risk_level<=.7&&m.approval_required===false&&data.status==="RACCOMANDATA","Orchestrator: esclusi casi sensibili, critici, sospesi o da approvare.");
 const ks=["impact","feasibility","speed","safety"];req(keys(data.weights,ks),"Contratto pesi Orchestrator non valido.");
 const cs=criteria(data.weights,{impact:"Efficacia",feasibility:"Fattibilità (giudizio)",speed:"Rapidità",safety:"Sicurezza (giudizio da compilare)"});
 req(Array.isArray(data.options),"Alternative Orchestrator mancanti.");
 const a=data.options.map(o=>{
  req(obj(o)&&["user","template"].includes(o.source)&&typeof o.permitted==="boolean"&&typeof o.eligible==="boolean"&&Array.isArray(o.constraint_violations)&&ks.slice(0,3).every(k=>unit(o[k]))&&unit(o.risk_level),"Alternativa Orchestrator non valida.");
  const blocked=!o.permitted||!o.eligible||o.constraint_violations.length>0;
  // Do not turn 1-risk into safety or trust legacy confidence/approval.
  return {id:o.id,name:o.title,values:o.source==="user"?{impact:o.impact,feasibility:o.feasibility,speed:o.speed}:{},blocked};
 });
 return makeDraft(n,cs,a,"ORCHESTRATOR","Sicurezza numerica da compilare: non deriva dal rischio storico; progetti, vincoli e motivi devono essere riesaminati.");
}
function layer(data){
 const n=data?.normalized_state,m=data?.metadata;
 req(data?.algorithm_version==="PENSAI_RISOLVO_2.1"&&obj(m)&&m.protocol_version==="1.0"&&m.execution_authorized===false,"Atteso risultato Layer 1.0, non un pacchetto PAP.");
 req(obj(n)&&unit(n.risk_level)&&n.risk_level<=.7&&typeof n.priority==="string"&&!/critic|urgent/i.test(n.priority)&&m.human_approval_required===false&&data.via_unica?.status==="PROPOSTA_OPERATIVA","Layer: caso sospeso, critico o ad alto rischio.");
 const cs=criteria(data.weights);
 req(Array.isArray(data.options),"Alternative Layer mancanti.");
 const a=data.options.map(o=>{
  req(obj(o)&&[true,false,null].includes(o.eligible)&&keys(o.criteria,cs.map(c=>c.key))&&Object.values(o.criteria).every(unit),"Alternativa Layer non valida.");
  return {id:o.id,name:o.name,values:o.criteria,blocked:o.eligible===false};
 });
 return makeDraft({title:n.problem,objective:n.objective,deadline:n.deadline},cs,a,"LAYER","Le stime del Layer restano dichiarate. Vincoli, interpretazione dei criteri e ammissibilità devono essere riesaminati.");
}
function foundation(data){
 const m=data?.metadata,n=data?.normalized_state;
 req(obj(m)&&m.software_version==="0.1.0"&&m.foundation_version==="0.1"&&m.algorithm_version==="PENSAI_RISOLVO_2.1"&&m.execution_authorized===false,"Atteso esito Foundation 0.1.0.");
 req(obj(n)&&n.priority!=="CRITICAL"&&data.via_unica?.status==="RACCOMANDAZIONE","Foundation: caso non raccomandato o critico.");
 req(keys(data.weights,["impact","feasibility","efficiency"]),"Pesi Foundation non validi.");
 const cs=criteria(data.weights,{impact:"Efficacia",feasibility:"Fattibilità (giudizio)",efficiency:"Efficienza"});
 req(Array.isArray(data.options),"Alternative Foundation mancanti.");
 const a=data.options.map(o=>{
  req(obj(o)&&typeof o.eligible==="boolean"&&obj(o.gates)&&keys(o.ratings,cs.map(c=>c.key))&&Object.values(o.ratings).every(v=>v===null||unit(v)),"Alternativa Foundation non valida.");
  return {id:o.id,name:o.label,values:o.ratings,blocked:!o.eligible||Object.values(o.gates).includes("FAIL")};
 });
 return makeDraft(n,cs,a,"FOUNDATION","Foundation è una baseline: nessuna attestazione, rischio, confidenza o ammissibilità positiva ereditata.");
}
function coreUnico(data){
 req(data?.contract_version==="1.0.0"&&obj(data.decision_metadata)&&Array.isArray(data.rubric)&&Array.isArray(data.seed_options)&&["low","normal"].includes(data.priority)&&!data.human_override&&!data.rubric_hash_registered,"Atteso input Core Unico 1.0 a basso rischio, senza override o rubric registrate.");
 const rs=data.rubric;req(rs.length>=1&&rs.length<=20&&new Set(rs.map(r=>r.key)).size===rs.length&&rs.every(r=>obj(r)&&token(r.key)&&Number.isSafeInteger(r.weight_basis)&&r.weight_basis>=1&&r.weight_basis<=10000&&(r.invert===undefined||typeof r.invert==="boolean")&&(r.critical===undefined||typeof r.critical==="boolean")&&r.min_percentile==null&&(r.min_absolute==null||unit(r.min_absolute))&&(!r.critical||unit(r.min_absolute))),"Rubric Core Unico non supportata: usare pesi espliciti in basis point, senza percentili.");
 const cs=criteria(Object.fromEntries(rs.map(r=>[r.key,r.weight_basis/10000]))).map(c=>({...c,direction:rs.find(r=>r.key===c.key).invert?"cost":"benefit"}));
 req(Array.isArray(data.hard_constraints)&&data.hard_constraints.every(v=>typeof v==="string"),"Vincoli Core Unico non validi.");
 const a=data.seed_options.map(o=>{
  req(obj(o)&&obj(o.data)&&obj(o.data.scores)&&Object.values(o.data.scores).every(unit)&&Array.isArray(o.data.violates)&&o.data.violates.every(x=>typeof x==="string"),"Alternativa Core Unico non valida.");
  const blocked=o.data.violates.some(v=>data.hard_constraints.includes(v))||rs.some(r=>r.critical&&(!unit(o.data.scores[r.key])||(r.invert?1-o.data.scores[r.key]:o.data.scores[r.key])<r.min_absolute));
  return {id:o.id,name:o.label,values:o.data.scores,blocked};
 });
 return makeDraft(data,cs,a,"CORE_UNICO","Input Core Unico: affidabilità, penalità e score storico non sono riprodotti. Violazioni note e minimi critici non rispettati restano bloccanti; scadenza, vincoli e soglie da riesaminare.");
}
async function worker(entry){
 const fields=["sequence","record_id","created_at","previous_hash","report_hash","entry_hash","report"];
 req(keys(entry,fields)&&Number.isSafeInteger(entry.sequence)&&entry.sequence>=1&&typeof entry.record_id==="string"&&entry.record_id.length<=100&&typeof entry.created_at==="string"&&Number.isFinite(Date.parse(entry.created_at))&&[entry.previous_hash,entry.report_hash,entry.entry_hash].every(hex),"Attesa una singola registrazione Worker RISOLVO; non l'intera catena.");
 req(entry.sequence!==1||entry.previous_hash==="0".repeat(64),"Genesis Worker incoerente.");
 req(await C.digest(C.canonical(entry.report))===entry.report_hash,"Hash rapporto Worker non coincide.");
 const body={registry_version:"PENSAI_REGISTRY_1",sequence:entry.sequence,record_id:entry.record_id,created_at:entry.created_at,previous_hash:entry.previous_hash,report_hash:entry.report_hash};
 req(await C.digest(C.canonical(body))===entry.entry_hash,"Hash registrazione Worker non coincide.");
 return {...C.risolvo(entry.report),source:"WORKER",info:"Hash della singola registrazione coerenti; non autenticano attore, catena completa o fonti. Le evidenze Worker non diventano gate."};
}
// PAP is metadata-only structural preflight, not a second decision engine.
const pkeys=["protocol_version","request_id","packet_id","layer_id","revision","status","dependencies","artifact","evidence_refs","assumptions","conflicts","validation"];
function pap(data){
 const ps=Array.isArray(data.packets)?data.packets:[data];
 req(ps.length>=1&&ps.length<=27,"Pacchetti PAP: da 1 a 27.");
 const seen=new Map(), latest=new Map();
 let request=null;
 for(const p of ps){
  req(keys(p,pkeys)&&p.protocol_version==="1.0"&&token(p.request_id)&&token(p.packet_id)&&/^L[0-8]$/.test(p.layer_id)&&Number.isSafeInteger(p.revision)&&p.revision>=1&&p.revision<=3&&["READY","REVIEW","BLOCKED"].includes(p.status)&&obj(p.artifact),"Pacchetto PAP non valido.");
  for(const k of ["dependencies","evidence_refs","assumptions","conflicts","validation"])req(Array.isArray(p[k])&&p[k].length<=100&&p[k].every(v=>typeof v==="string"&&v.trim()&&v.length<=1000),"Voci PAP non valide.");
  req(!seen.has(p.packet_id)&&(!request||request===p.request_id),"ID duplicati o richieste PAP diverse.");request=p.request_id;
  const prior=latest.get(p.layer_id);
  req(p.revision===(prior?.revision??0)+1,"Revisione non consecutiva o oltre tre tentativi.");
  req(new Set(p.dependencies).size===p.dependencies.length&&p.dependencies.every(d=>token(d)&&seen.has(d)),"Dipendenza PAP mancante o futura.");
  const n=Number(p.layer_id.slice(1));
  req(p.dependencies.every(d=>Number(seen.get(d).layer_id.slice(1))<n),"Dipendenza PAP non a monte.");
  if(p.status==="READY"&&n>0)req(p.dependencies.includes(latest.get("L"+(n-1))?.packet_id),"Pacchetto READY senza predecessore corrente.");
  seen.set(p.packet_id,p);latest.set(p.layer_id,p);
 }
 const rows=[];let ok=true;
 for(let n=0;n<6;n++){
  const p=latest.get("L"+n);let status=p?.status??"MISSING";
  if(p&&status==="READY"&&(!p.validation.length||p.conflicts.length||p.dependencies.some(d=>{const a=seen.get(d);return latest.get(a.layer_id)!==a||a.status!=="READY";})))status="STALE_OR_REVIEW";
  if(status!=="READY")ok=false;rows.push({layer:"L"+n,status,revision:p?.revision??0});
 }
 // L6-8 are already-executed historical artifacts; cannot approve current RC4.
 return {status:ok?"STRUCTURALLY_READY":"REVIEW_REQUIRED",rows,packets:ps.length};
}
async function history(env){
 const ks=["decisions","evidence","feedback","rubric_versions","test_runs","release_versions","reward_events","lessons_learned"],ss=["PROPOSED","REVIEWED","APPROVED","REJECTED"],v=env?.payload;
 const count=x=>Number.isSafeInteger(x)&&x>=0;
 req(keys(env,["payload","sha256"])&&hex(env.sha256)&&keys(v,["format","source_sha256","captured_at","counts","lesson_status_counts","reward_marked_verified","trust","execution_authorized"])&&v.format==="PENSAI_HISTORY_0.2"&&hex(v.source_sha256)&&typeof v.captured_at==="string"&&Number.isFinite(Date.parse(v.captured_at))&&v.trust==="LEGACY_DECLARED_NOT_AUTHENTICATED"&&v.execution_authorized===false,"Atteso inventario storico minimizzato 0.2.");
 req(keys(v.counts,ks)&&ks.every(k=>count(v.counts[k]))&&keys(v.lesson_status_counts,ss)&&ss.every(k=>count(v.lesson_status_counts[k]))&&ss.reduce((a,k)=>a+v.lesson_status_counts[k],0)===v.counts.lessons_learned&&count(v.reward_marked_verified)&&v.reward_marked_verified<=v.counts.reward_events,"Conteggi archivio non validi.");
 req(await C.digest(C.canonical(v))===env.sha256,"Hash inventario storico non coincide.");
 return v;
}
async function capsule(response,prov={}){
 const b=C.capsule(response,{browser_sha256:prov.browser_sha256??[]});
 const t=prov.source??"MANUAL",sha=prov.source_sha256??null,pa=prov.pap_sha256??null;
 req(types.includes(t)&&(t==="MANUAL"?sha===null:hex(sha))&&(pa===null||hex(pa)),"Provenienza Hub non valida.");
 delete b.risolvo_sha256;
 const payload={...b,format:"PENSAI_EXPERIENCE_0.2",draft_source:t,source_sha256:sha,pap_sha256:pa,pap_preflight:pa===null?"NOT_ATTACHED":"STRUCTURALLY_READY"};
 return {payload,sha256:await C.digest(C.canonical(payload))};
}
return {orchestrator,layer,foundation,coreUnico,worker,pap,history,capsule,types};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=HUB;
