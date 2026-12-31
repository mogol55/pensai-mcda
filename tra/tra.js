/* PENSAI TRA — experimental, local input preparation and human-only review.
   Only RC4 scores, grants formal eligibility, and records the decision. */
const TRA=(()=>{
"use strict";
const C=typeof CONNECT!=="undefined"?CONNECT:require("../connect/connect.js");
const FORMAT="PENSAI_TRA_PROFILE_1.0",PROFILE="PENSAI_TRA_EXPERIMENTAL_1.1";
const W=Object.freeze({effectiveness:.25,safety:.25,accessibility:.20,affordability:.15,autonomy:.10,speed:.05});
const ratings=Object.keys(W).filter(k=>k!=="affordability");
const labels={effectiveness:"Efficacia",safety:"Sicurezza (giudizio)",accessibility:"Accessibilità",affordability:"Convenienza monetaria",autonomy:"Autonomia",speed:"Rapidità"};
const gates=["logic","ethics","safety","feasibility","uncertainty","revisability"];
const MIN_E=.60,MIN_S=.80,MIN_SCORE=.40,TOL=.05;
const req=(ok,msg)=>{if(!ok)throw Error(msg)};
const obj=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const keys=(v,ks)=>obj(v)&&Object.keys(v).length===ks.length&&ks.every(k=>Object.hasOwn(v,k));
const tok=v=>typeof v==="string"&&v.length<=40&&/^[A-Za-z][A-Za-z0-9_-]{0,39}$/.test(v)&&!/[\r\n]/.test(v);
const unit=v=>typeof v==="number"&&Number.isFinite(v)&&v>=0&&v<=1;
const money=v=>v===null||(Number.isSafeInteger(v)&&v>=0&&v<=1e12);
const copy=v=>structuredClone(v);
const same=(a,b)=>C.canonical(a)===C.canonical(b);
const hex=v=>typeof v==="string"&&v.length===64&&/^[0-9a-f]{64}$/.test(v);
function text(v,n,empty=false){
 req(typeof v==="string"&&v.length<=n&&C.noBidi(v)&&!/[\x00-\x1f\x7f]|[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b|\bIT\d{2}[A-Z]\d{10}[A-Z0-9]{12}\b/i.test(v)&&(empty||v.trim()),"TRA: testo mancante o non valido; usare casi sintetici.");
 return v.trim();
}
function affordability(cost,budget){
 if(cost===null||(cost>0&&budget===null))return null;
 if(cost===0)return 1;
 return budget===0?0:Math.max(0,1-cost/budget);
}
function constraints(a,budget){
 const failures=[],unknowns=[],v=a.values,c=a.cost_cents;
 if(c===null)unknowns.push("COST_UNKNOWN");
 else if(c>0&&budget===null)unknowns.push("BUDGET_UNKNOWN");
 else if(budget!==null&&c>budget)failures.push("OVER_BUDGET");
 for(const [k,min] of [["effectiveness",MIN_E],["safety",MIN_S],["accessibility",0]]){
  if(v[k]===null)unknowns.push(k.toUpperCase()+"_UNKNOWN");
  else if(k==="accessibility"?v[k]===0:v[k]<min)failures.push(k.toUpperCase()+"_BELOW_FLOOR");
 }
 return {failures,unknowns};
}
function load(data){
 const ks=["format","case","budget_cents","same_cost_horizon","resources_reviewed","zero_cost_search_completed","no_usable_free_reason","alternatives"];
 req(keys(data,ks)&&data.format===FORMAT&&keys(data.case,["title","objective","deadline"])&&money(data.budget_cents)&&data.same_cost_horizon===true&&data.resources_reviewed===true&&data.zero_cost_search_completed===true,"TRA: formato, budget o dichiarazioni di ricerca non validi.");
 req(typeof data.case.deadline==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(data.case.deadline)&&C.timestamp(data.case.deadline+"T00:00:00Z"),"TRA: scadenza ISO non valida.");
 const c={title:text(data.case.title,500),objective:text(data.case.objective,500),deadline:data.case.deadline};
 const reason=text(data.no_usable_free_reason,500,true);
 req(Array.isArray(data.alternatives)&&data.alternatives.length>=2&&data.alternatives.length<=20,"TRA: richieste 2–20 alternative.");
 const ids=new Set();
 const alts=data.alternatives.map(a=>{
  req(keys(a,["id","name","cost_cents","values"])&&tok(a.id)&&!ids.has(a.id)&&money(a.cost_cents)&&keys(a.values,ratings)&&ratings.every(k=>a.values[k]===null||unit(a.values[k])),"TRA: alternativa, costo, valori o ID non validi.");
  ids.add(a.id);return {id:a.id,name:text(a.name,180),cost_cents:a.cost_cents,values:Object.fromEntries(ratings.map(k=>[k,a.values[k]]))};
 });
 const out={format:FORMAT,case:c,budget_cents:data.budget_cents,same_cost_horizon:true,resources_reviewed:true,zero_cost_search_completed:true,no_usable_free_reason:reason,alternatives:alts};
 const usableFree=alts.some(a=>a.cost_cents===0&&Object.values(constraints(a,out.budget_cents)).every(v=>v.length===0)&&ratings.every(k=>a.values[k]!==null));
 req(usableFree||reason.length>0,"TRA: motiva l'assenza di alternative gratuite utilizzabili, non solo l'assenza di costi zero.");
 return out;
}
function criteria(){return Object.keys(W).map(k=>({key:k,label:labels[k],weight:W[k],direction:"benefit",scale:{type:"unit",meaning_min:"Insufficiente",meaning_max:"Ottimo"}}));}
function allValues(a,budget){return {...a.values,affordability:affordability(a.cost_cents,budget)};}
function draft(input){
 const x=load(input);
 return {case:copy(x.case),criteria:criteria(),alternatives:x.alternatives.map(a=>({id:a.id,name:a.name,values:allValues(a,x.budget_cents),gates:Object.fromEntries(gates.map(k=>[k,"UNKNOWN"]))}))};
}
function declaredEvidence(a,caseData){
 return Array.isArray(a.evidence)&&a.evidence.length>0&&!a.evidence.some(e=>e.outcome==="CONTRADICTS"||e.outcome==="UNDETERMINED")&&a.evidence.some(e=>e.outcome==="SUPPORTS"&&e.independent_attestation===true&&typeof e.reviewer_id==="string"&&e.reviewer_id.toLowerCase()!==caseData.proposer_id.toLowerCase());
}
function prepare(input,request){
 const x=load(input),r=copy(request);
 req(keys(r,["version","case","policy","alternatives"])&&r.version==="pensai-mcda-0.2"&&keys(r.case,["title","objective","deadline","priority","proposer_id"])&&["LOW","MEDIUM"].includes(r.case.priority)&&tok(r.case.proposer_id)&&same(x.case,{title:r.case.title,objective:r.case.objective,deadline:r.case.deadline}),"TRA: caso modificato, priorità non supportata o ID non valido; reimporta il profilo.");
 req(keys(r.policy,["version","minimum_score","criteria"])&&r.policy.version==="1.0.0"&&unit(r.policy.minimum_score)&&r.policy.minimum_score>=MIN_SCORE&&same(r.policy.criteria,criteria()),"TRA: policy/fattori modificati: ripristina il profilo (soglia minima ≥ 0,40).");
 req(Array.isArray(r.alternatives)&&r.alternatives.length===x.alternatives.length,"TRA: alternative modificate; reimporta il profilo.");
 const seen=new Set(),notes=[];
 for(const a of r.alternatives){
  const original=x.alternatives.find(o=>o.id===a.id);
  req(keys(a,["id","name","values","gates","risk_level","confidence","evidence"])&&original&&!seen.has(a.id)&&a.name===original.name&&same(a.values,allValues(original,x.budget_cents))&&keys(a.gates,gates)&&gates.every(k=>["PASS","FAIL","UNKNOWN"].includes(a.gates[k]))&&(a.risk_level===null||unit(a.risk_level))&&(a.confidence===null||unit(a.confidence))&&Array.isArray(a.evidence)&&a.evidence.length<=30,"TRA: alternative o giudizi cambiati; reimporta il profilo.");
  seen.add(a.id);
  const c=constraints(original,x.budget_cents);
  if(c.failures.includes("SAFETY_BELOW_FLOOR"))a.gates.safety="FAIL";
  else if(c.unknowns.includes("SAFETY_UNKNOWN")&&a.gates.safety!=="FAIL")a.gates.safety="UNKNOWN";
  if(c.failures.length)a.gates.feasibility="FAIL";
  else if(c.unknowns.length&&a.gates.feasibility==="PASS")a.gates.feasibility="UNKNOWN";
  notes.push({id:a.id,...c});
 }
 const freeReady=r.alternatives.some(a=>x.alternatives.find(o=>o.id===a.id).cost_cents===0&&Object.values(a.gates).every(v=>v==="PASS")&&Object.values(a.values).every(unit)&&unit(a.risk_level)&&a.risk_level<=.7&&unit(a.confidence)&&a.confidence>=.4&&declaredEvidence(a,r.case));
 req(freeReady||x.no_usable_free_reason.length>0,"TRA: nessuna alternativa gratuita appare ammissibile dai controlli dichiarati; motiva la situazione nel profilo e reimporta.");
 return {request:r,context:x,notes};
}
function reviewBound(r,x,out){
 const m=out?.metadata,v=out?.via_unica;
 req(obj(m)&&obj(v)&&m.software_version==="0.2.0rc4"&&m.algorithm_version==="PENSAI_RISOLVO_2.1"&&C.timestamp(m.timestamp)&&typeof m.request_id==="string"&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(m.request_id)&&m.request_id.length===36&&m.execution_authorized===false&&m.rust_verification==="MATCHED"&&Number.isSafeInteger(m.audit?.sequence)&&m.audit.sequence>0&&hex(m.audit.head)&&m.policy_version===r.policy.version&&m.minimum_score===r.policy.minimum_score,"TRA: risposta RC4 non verificabile.");
 req(same(out.normalized_state,{title:r.case.title,objective:r.case.objective,deadline:r.case.deadline,priority:r.case.priority})&&keys(out.weights,Object.keys(W))&&Object.keys(W).every(k=>unit(out.weights[k])&&Math.abs(out.weights[k]-W[k])<1e-12),"TRA: risposta di un altro caso o profilo.");
 req(Array.isArray(out.options)&&out.options.length===r.alternatives.length&&Array.isArray(out.options_eligible)&&new Set(out.options_eligible).size===out.options_eligible.length,"TRA: risposta non coerente.");
 const ids=new Set();
 for(const a of out.options){
  const sent=r.alternatives.find(o=>o.id===a.id);
  req(sent&&!ids.has(a.id)&&same(a.ratings,sent.values)&&a.risk_level===sent.risk_level&&a.confidence===sent.confidence&&obj(a.gates)&&gates.every(k=>a.gates[k]===sent.gates[k])&&a.gates.evidence===(sent.evidence.some(e=>e.outcome==="CONTRADICTS")?"FAIL":declaredEvidence(sent,r.case)?"PASS":"UNKNOWN")&&a.evidence_count===sent.evidence.length&&typeof a.eligible==="boolean"&&(a.score===null||unit(a.score)),"TRA: risposta non corrisponde alla richiesta inviata.");
  ids.add(a.id);
  if(a.eligible)req(Object.values(a.gates).every(k=>k==="PASS")&&unit(a.risk_level)&&unit(a.confidence)&&Object.values(a.ratings).every(unit),"TRA: ammissibilità incoerente.");
 }
 req(out.options_eligible.every(id=>out.options.some(a=>a.id===id&&a.eligible)),"TRA: elenco ammissibili incoerente.");
 const advice={profile:PROFILE,status:"NO_COST_ADVISORY",candidate_id:null,execution_authorized:false,changes_via_unica:false};
 req(["RACCOMANDAZIONE","ASTENSIONE","APPROVAZIONE_UMANA_RICHIESTA"].includes(v.status),"TRA: esito sconosciuto.");
 if(v.status!=="RACCOMANDAZIONE")return advice;
 const chosen=out.options.find(a=>a.id===v.option_id);
 req(chosen?.eligible&&out.options_eligible.includes(chosen.id)&&unit(chosen.score)&&chosen.score===v.score&&chosen.score>=Math.max(MIN_SCORE,r.policy.minimum_score)&&chosen.risk_level===v.risk_level&&chosen.risk_level<=.7&&chosen.confidence===v.confidence&&chosen.confidence>=.4,"TRA: raccomandazione non coerente.");
 const cost=id=>x.alternatives.find(a=>a.id===id).cost_cents;
 const chosenCost=cost(chosen.id);
 if(chosenCost===null||chosenCost===0)return advice;
 const candidates=out.options.filter(a=>a.id!==chosen.id&&a.eligible&&out.options_eligible.includes(a.id)&&cost(a.id)!==null&&cost(a.id)<chosenCost&&unit(a.score)&&a.score>=Math.max(MIN_SCORE,r.policy.minimum_score)&&chosen.score>=a.score&&chosen.score-a.score<=TOL+1e-12&&a.ratings.safety>=chosen.ratings.safety&&a.risk_level<=Math.min(.7,chosen.risk_level)&&a.confidence>=.4);
 candidates.sort((a,b)=>cost(a.id)-cost(b.id)||b.score-a.score||(a.id<b.id?-1:a.id>b.id?1:0));
 if(candidates.length){const a=candidates[0];Object.assign(advice,{status:"HUMAN_REVIEW_COST_PREFERENCE",candidate_id:a.id,saved_cents:chosenCost-cost(a.id),score_gap:chosen.score-a.score});}
 return advice;
}
// One-shot local association: immutable snapshots of the exact request and context.
// Caller must obtain responseRaw from the corresponding same-origin fetch, not from disk.
async function begin(input,request){
 const {request:r,context:x,notes}=prepare(input,request);
 const body=JSON.stringify(r),ctx=JSON.stringify(x);
 const request_sha256=await C.digest(body),context_sha256=await C.digest(ctx);
 let consumed=false;
 return Object.freeze({body,notes:copy(notes),async accept(responseRaw){
  req(!consumed,"TRA: risposta già associata.");consumed=true;
  const out=C.parse(responseRaw),advice=reviewBound(r,x,out);
  const m=out.metadata;
  const receipt={format:"PENSAI_TRA_RECEIPT_1.0",profile:PROFILE,request_sha256,context_sha256,response_sha256:await C.digest(responseRaw),request_id:m.request_id,timestamp:m.timestamp,audit_sequence:m.audit.sequence,audit_head:m.audit.head,engine_status:out.via_unica.status,advisory_status:advice.status,trust:"LOCAL_SESSION_HASH_COMMITMENT_NOT_AUTHENTICATED",execution_authorized:false,changes_via_unica:false};
  return {advice,receipt:{payload:receipt,sha256:await C.digest(C.canonical(receipt))}};
 }});
}
return {FORMAT,PROFILE,load,draft,criteria,prepare,begin,affordability,constraints};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=TRA;
