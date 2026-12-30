/* Observations of source integrity only, never factual attestation or authorization. */
const SAPIENS_VALIDATION=(()=>{
"use strict";
const need=(v,m)=>{if(!v)throw Error("SAPIENS validation: "+m);};
const obj=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const keys=(v,k)=>obj(v)&&Object.keys(v).length===k.length&&k.every(x=>Object.hasOwn(v,x));
const num=v=>Number.isSafeInteger(v)&&v>=0;
const sum=v=>Object.values(v).reduce((a,b)=>a+b,0);
function counters(x,allowed){need(obj(x)&&Object.entries(x).every(([k,v])=>allowed.includes(k)&&num(v)),"invalid counters");return x;}
function parse(report,catalog){
 need(keys(report,["format","date","triage","manifest","sources","external","verified_external_claims","publication"])&&report.format==="PENSAI_SAPIENS_VALIDATION_1.0"&&report.date==="2026-12-30"&&report.publication==="BLOCKED_PENDING_EDITORIAL_REVIEW"&&report.verified_external_claims===0,"invalid report");
 const m=report.manifest;
 need(keys(m,["format","records","statuses","bytes_read","knowledge_verified","publication"])&&m.format==="PENSAI_SAPIENS_MANIFEST_CHECK_1.0"&&m.knowledge_verified===0&&m.publication===report.publication&&num(m.records)&&num(m.bytes_read),"manifest invalid");
 need(sum(counters(m.statuses,["HASH_MATCH","MISSING","SIZE_MISMATCH","HASH_MISMATCH","INVALID_RECORD","UNSAFE_OR_UNREADABLE","LIMIT_REVIEW"]))===m.records,"manifest count mismatch");
 const t=report.triage;
 if(t!==null){
  need(keys(t,["format","files","bytes","skipped","categories","statuses","flags","text_read_bytes","hashed_text_files","distinct_text_hashes","duplicate_text_copies","max_text_bytes","validated_knowledge","publication"])&&t.format==="PENSAI_SAPIENS_TRIAGE_1.0"&&t.publication===report.publication&&t.validated_knowledge===0,"triage invalid");
  need(["files","bytes","skipped","text_read_bytes","hashed_text_files","distinct_text_hashes","duplicate_text_copies","max_text_bytes"].every(k=>num(t[k]))&&t.max_text_bytes===2097152,"triage count invalid");
  need(sum(counters(t.categories,["text","office","archive","other"]))===t.files&&sum(counters(t.statuses,["METADATA_ONLY","SIZE_LIMIT_REVIEW","READ_ERROR_OR_CHANGED","QUARANTINE","EDITORIAL_REVIEW_REQUIRED"]))===t.files,"triage totals mismatch");
  need(t.hashed_text_files===(t.statuses.QUARANTINE||0)+(t.statuses.EDITORIAL_REVIEW_REQUIRED||0)&&t.distinct_text_hashes+t.duplicate_text_copies===t.hashed_text_files&&t.hashed_text_files<=(t.categories.text||0),"hash count mismatch");
  need(Object.values(counters(t.flags,["personal_email","possible_personal_id","possible_secret","rights_reference","source_reference","active_markup","encoding_unknown","binary_or_nul","json_invalid"])).every(x=>x<=t.hashed_text_files),"flag count invalid");
 }
 need(Array.isArray(report.sources)&&report.sources.length===catalog.length,"catalog coverage invalid");
 const seen=new Set();
 for(const x of report.sources){
  need(keys(x,["id","status","anchor_count","anchors_matched"])&&catalog.some(c=>c.id===x.id)&&!seen.has(x.id)&&["HASH_MATCH","HASH_MISMATCH","MISSING","UNREADABLE"].includes(x.status)&&num(x.anchor_count)&&x.anchor_count<=20&&num(x.anchors_matched)&&x.anchors_matched<=x.anchor_count&&(x.status==="HASH_MATCH"||x.anchors_matched===0),"source check invalid");
  seen.add(x.id);
 }
 need(Array.isArray(report.external)&&report.external.length===5&&new Set(report.external.map(x=>x.id)).size===5,"external checks invalid");
 for(const x of report.external)need(keys(x,["id","status","http"])&&["iea","ember","world_bank","who","nist"].includes(x.id)&&((x.status==="HTTP_RESPONSE"&&num(x.http)&&x.http>=100&&x.http<=599)||(x.status==="UNREACHABLE"&&x.http===null)),"external status invalid");
 return structuredClone(report);
}
function label(report,id){
 const x=report.sources.find(s=>s.id===id);
 if(!x)return "Nessun controllo documentale locale registrato.";
 if(x.status!=="HASH_MATCH")return "Impronta non confermata: revisione obbligatoria.";
 return "Impronta fonte confermata il "+report.date+(x.anchor_count?" · "+x.anchors_matched+"/"+x.anchor_count+" ancore testuali riscontrate":" · nessun controllo testuale mirato")+". Non è verifica del fatto o dei diritti.";
}
return Object.freeze({parse,label});
})();
if(typeof module!=="undefined"&&module.exports)module.exports=SAPIENS_VALIDATION;
