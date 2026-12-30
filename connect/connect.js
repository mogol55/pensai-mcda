/* PENSAI CONNECT 0.1: adapters only, never scoring or attesting. */
const CONNECT=(()=>{
"use strict";
const version="PENSAI_CONNECT_0.1.1";
const criteria=[["impact","Efficacia"],["cost","Convenienza"],["time","Rapidità"],["safety","Sicurezza (giudizio)"],["ethics","Etica (giudizio)"]];
const gateKeys=["logic","ethics","safety","feasibility","uncertainty","revisability"];
const hex=/^[a-f0-9]{64}$/, idPattern=/^[A-Za-z][A-Za-z0-9_-]{0,39}$/;
const uuid=/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i;
const statuses=["RACCOMANDAZIONE","ASTENSIONE","APPROVAZIONE_UMANA_RICHIESTA"];
const req=(test,msg)=>{if(!test)throw Error(msg);};
const obj=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const bidi=/[\u061c\u200e\u200f\u202a-\u202e\u2066-\u206f]/;
const noBidi=x=>typeof x==="string"&&!bidi.test(x);
function timestamp(x){
 if(typeof x!=="string")return false;
 const m=/^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,6})?(?:Z|[+-]([0-9]{2}):([0-9]{2}))$/.exec(x);
 if(!m||m[0]!==x)return false;
 const [y,mo,d,h,mi,se]=m.slice(1,7).map(Number);
 const leap=y%4===0&&(y%100!==0||y%400===0);
 return y>=1&&mo>=1&&mo<=12&&d>=1&&d<=[31,leap?29:28,31,30,31,30,31,31,30,31,30,31][mo-1]&&h<=23&&mi<=59&&se<=59&&(m[7]===undefined||(Number(m[7])<=23&&Number(m[8])<=59));
}
function boundedDepth(raw){
 let depth=0,quoted=false,escaped=false;
 for(const c of raw){
  if(quoted){if(escaped)escaped=false;else if(c==="\\")escaped=true;else if(c==='"')quoted=false;}
  else if(c==='"')quoted=true;
  else if(c==="["||c==="{"){req(++depth<=64,"JSON troppo annidato.");}
  else if(c==="]"||c==="}")depth--;
 }
}
const safeText=(x,max,label)=>{req(typeof x==="string"&&x.trim().length>0&&x.length<=max&&noBidi(x)&&!/[\x00-\x1f\x7f]/.test(x),label+" non valido.");req(!/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}|\bIT\d{2}[A-Z]\d{10}[A-Z0-9]{12}\b|\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b/i.test(x),label+": rimuovi i dati identificativi.");return x.trim();};
const checkDate=x=>typeof x==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(x)&&Number.isFinite(Date.parse(x+"T00:00:00Z"))&&new Date(x+"T00:00:00Z").toISOString().slice(0,10)===x;
function parse(raw){
 req(typeof raw==="string"&&new TextEncoder().encode(raw).length<=1048576,"File JSON oltre 1 MiB.");
 boundedDepth(raw);
 const data=JSON.parse(raw,(k,v)=>{req(!["__proto__","prototype","constructor"].includes(k)&&noBidi(k)&&(typeof v!=="string"||noBidi(v)),"Chiave o testo JSON non ammesso.");return v});
 req(obj(data),"Oggetto JSON richiesto.");return data;
}
async function digest(raw){return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(raw))),x=>x.toString(16).padStart(2,"0")).join("");}
function risolvo(data){
 req(obj(data)&&data.metadata?.algorithm_version==="PENSAI_RISOLVO_2.2","Atteso un risultato RISOLVO 2.2 (non un registro).");
 req(data.metadata.professional_domain===false&&!data.metadata.adaptive_profile?.urgent&&!data.metadata.adaptive_profile?.critical_review,"Caso sensibile, urgente o non classificato: escluso dal pilot.");
 let n=data.normalized_state;
 req(obj(n)&&typeof n.deadline==="string"&&n.deadline.trim().length>0&&n.deadline.length<=500,"Scadenza RISOLVO non valida.");
 req(typeof n.domain==="string"&&n.domain!=="Salute / legale / finanza","Dominio sensibile o non dichiarato.");
 const title=safeText(n.title,500,"Titolo"), objective=safeText(n.objective,500,"Obiettivo");
 req(obj(data.weights)&&criteria.every(([k])=>typeof data.weights[k]==="number"&&Number.isFinite(data.weights[k])&&data.weights[k]>=0&&data.weights[k]<=1)&&Math.abs(criteria.reduce((s,[k])=>s+data.weights[k],0)-1)<1e-6&&Object.keys(data.weights).length===5,"Pesi RISOLVO non validi.");
 req(Array.isArray(data.options)&&data.options.length>=2&&data.options.length<=8,"Attese 2–8 alternative RISOLVO.");
 let ids=new Set(), allHeuristic=!!data.metadata.adaptive_profile?.template_estimate||!!data.metadata.adaptive_profile?.initial_estimate;
 const mapped=data.options.map(o=>{
  req(obj(o)&&typeof o.id==="string"&&idPattern.test(o.id)&&!ids.has(o.id),"ID alternativa non valido o duplicato.");ids.add(o.id);
  req(obj(o.ratings)&&criteria.every(([k])=>Number.isInteger(o.ratings[k])&&o.ratings[k]>=0&&o.ratings[k]<=10),"Giudizi RISOLVO non validi: richiesti interi 0–10.");
  req(["yes","no","unknown"].includes(o.feasibility),"Fattibilità origine mancante o non valida.");
  const name=safeText(o.name,200,"Nome alternativa");
  const declared=!allHeuristic&&o.score_kind==="Valutazione dichiarata";
  // A negative source assertion stays visible as FAIL; no legacy rule is allowed to create PASS.
  const gateValues=Object.fromEntries(gateKeys.map(k=>[k,k==="feasibility"&&o.feasibility==="no"?"FAIL":"UNKNOWN"]));
  return {id:o.id,name,values:Object.fromEntries(criteria.map(([k])=>[k,declared?String(o.ratings[k]/10):""])),gates:gateValues,legacyFeasibility:o.feasibility,ratingsDeclared:declared};
 });
 return {title,objective,deadline:checkDate(n.deadline)?n.deadline:"",needsDeadline:!checkDate(n.deadline),criteria:criteria.map(([key,label])=>({key,label,weight:String(data.weights[key]),direction:"benefit",type:"unit",meaning_min:"Giudizio minimo (0/10)",meaning_max:"Giudizio massimo (10/10)"})),alternatives:mapped,heuristic:mapped.some(x=>!x.ratingsDeclared)};
}
function browser(data){
 const p=obj(data.provider_result)?data.provider_result:data;
 req(p.provider==="pensai-browser"&&["chromium-readonly","chromium-deterministic"].includes(p.model),"Atteso un dossier PENSAI Browser 1.1.1.");
 req(Array.isArray(p.evidence)&&p.evidence.length<=100,"Dossier troppo grande o non valido (max 100 fonti).");
 const seen=new Set(), records=[];
 for(const x of p.evidence){
  req(obj(x)&&x.kind==="web_page"&&noBidi(x.url)&&x.url.length<=2000&&noBidi(x.title)&&x.title.length<=200&&typeof x.retrieved_at==="string"&&x.retrieved_at.length<=40&&Number.isFinite(Date.parse(x.retrieved_at))&&Number.isInteger(x.http_status)&&x.http_status>=200&&x.http_status<400,"Scheda fonte non valida.");
  let u;try{u=new URL(x.url)}catch{throw Error("URL fonte non valido.");}
  // Syntactic filter only. Never resolves DNS or fetches URLs.
  const host=u.hostname.toLowerCase().replace(/\.$/,"");
  req(["http:","https:"].includes(u.protocol)&&!u.username&&!u.password&&!u.search&&!u.hash&&(!u.port||["80","443"].includes(u.port))&&/^[a-z0-9-]+(?:\.[a-z0-9-]+)+$/i.test(host)&&/[a-z]/i.test(host.split(".").at(-1))&&!/\.(local|internal|localhost|test|invalid|lan|home|onion)$/i.test(host),"URL fonte non ammesso: solo host pubblici sintattici, senza credenziali, query o frammenti.");
  const url=u.href;if(seen.has(url))continue;seen.add(url);
  // Never import excerpts, assertions, links, provider confidence, or proof of independence.
  records.push({url,host,title:x.title.replace(/[\x00-\x1f\x7f]/g," ").trim().slice(0,200),retrieved_at:x.retrieved_at,http_status:x.http_status,attestation:"UNVERIFIED"});
 }
 return records;
}
function canonical(x){if(Array.isArray(x))return "["+x.map(canonical).join(",")+"]";if(obj(x))return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}";return JSON.stringify(x);}
function capsule(response,prov={}){
 const m=response?.metadata,v=response?.via_unica;
 req(obj(m)&&obj(v)&&m.software_version==="0.2.0rc4"&&m.rust_verification==="MATCHED"&&m.execution_authorized===false&&statuses.includes(v.status)&&typeof m.request_id==="string"&&m.request_id.length===36&&uuid.test(m.request_id)&&timestamp(m.timestamp)&&m.algorithm_version==="PENSAI_RISOLVO_2.1"&&Number.isSafeInteger(m.audit?.sequence)&&m.audit.sequence>=1&&typeof m.audit?.head==="string"&&m.audit.head.length===64&&hex.test(m.audit.head),"Esito RC4 non valido per esportazione.");
 const ri=prov.risolvo_sha256??null, bros=prov.browser_sha256??[];
 req((ri===null||(typeof ri==="string"&&ri.length===64&&hex.test(ri)))&&Array.isArray(bros)&&bros.length<=5&&bros.every(x=>typeof x==="string"&&x.length===64&&hex.test(x)),"Provenienza non valida.");
 return {format:"PENSAI_EXPERIENCE_0.1",software_version:m.software_version,algorithm_version:m.algorithm_version,request_id:m.request_id,timestamp:m.timestamp,status:v.status,rust_verification:m.rust_verification,execution_authorized:false,audit_sequence:m.audit.sequence,audit_head:m.audit.head,risolvo_sha256:ri,browser_sha256:[...new Set(bros)].sort()};
}
async function envelope(response,provenance){const payload=capsule(response,provenance);return {payload,sha256:await digest(canonical(payload))};}
return {version,parse,digest,risolvo,browser,capsule,envelope,canonical,timestamp,noBidi};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=CONNECT;
