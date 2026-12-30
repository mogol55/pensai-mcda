/* Local-only consultative reference catalogue. No decision or gate functions. */
const SAPIENS=(()=>{
"use strict";
const cats=["costituzione","enciclopedia","lessico","sapienza","ontologia","memoria","governance","domini","archivio"];
const states=["PROPOSTA","BOZZA","ADOZIONE_DICHIARATA","REVISIONE_APERTA","RIFERIMENTO_STORICO","RIFERIMENTO_INTERNO","REGISTRO","BLOCCATO","REVISIONE_LOCALE_DICHIARATA"];
const yes=(ok,msg)=>{if(!ok)throw Error("SAPIENS: "+msg);};
const object=v=>v!==null&&typeof v==="object"&&!Array.isArray(v);
const keys=(v,k)=>object(v)&&Object.keys(v).length===k.length&&k.every(x=>Object.hasOwn(v,x));
const sha=v=>typeof v==="string"&&/^[a-f0-9]{64}$/.test(v);
const integer=v=>Number.isSafeInteger(v)&&v>=0;
const id=v=>typeof v==="string"&&/^[a-z][a-z0-9_]{0,79}$/.test(v);
const norm=v=>v.normalize("NFKD").replace(/\p{M}/gu,"").toLowerCase();
function txt(v,max){
 yes(typeof v==="string"&&v.trim().length>0&&v.length<=max&&!/[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]|[\w.%+-]+@[\w.-]+\.[a-z]{2,}|https?:\/\/|(?:api[_ -]?key|password|token)\s*[:=]|-----BEGIN |<\/?[a-z]/i.test(v),"testo non minimizzato o non valido.");
 return v.trim();
}
function row(x,local=false){
 yes(keys(x,["id","category","title","status","summary","limits","sha256","size"])&&id(x.id)&&cats.includes(x.category)&&states.includes(x.status)&&sha(x.sha256)&&integer(x.size),"scheda non valida.");
 yes(local?x.status==="REVISIONE_LOCALE_DICHIARATA":x.status!=="REVISIONE_LOCALE_DICHIARATA","stato non consentito.");
 return {id:x.id,category:x.category,title:txt(x.title,160),status:x.status,summary:txt(x.summary,1100),limits:txt(x.limits,550),sha256:x.sha256,size:x.size};
}
function rows(a,local=false){
 yes(Array.isArray(a)&&a.length>0&&a.length<=(local?100:250),"numero schede non valido.");
 const used=new Set();
 return a.map(x=>{const r=row(x,local);yes(!used.has(r.id),"ID duplicato.");used.add(r.id);return r;});
}
function base(x){
 yes(keys(x,["format","snapshot","entries","inventory"])&&x.format==="PENSAI_SAPIENS_CATALOG_1.0"&&x.snapshot==="2026-12-30"&&object(x.inventory)&&x.inventory.publication==="BLOCCATO","catalogo non valido.");
 return rows(x.entries);
}
function local(x){
 yes(keys(x,["format","declaration","entries"])&&x.format==="PENSAI_SAPIENS_LOCAL_REVIEW_1.0"&&x.declaration==="REVIEWED_MINIMIZED_RIGHTS_AND_PRIVACY_DECLARED","dichiarazione di revisione locale mancante.");
 return rows(x.entries,true);
}
function inventory(x){
 yes(keys(x,["format","files","bytes","text_candidates","skipped","extensions"])&&x.format==="PENSAI_SAPIENS_INVENTORY_1.0"&&["files","bytes","text_candidates","skipped"].every(k=>integer(x[k]))&&x.text_candidates<=x.files&&Array.isArray(x.extensions)&&x.extensions.length<=200,"inventario non valido.");
 const used=new Set();let sum=0;
 for(const v of x.extensions){yes(keys(v,["extension","count"])&&typeof v.extension==="string"&&/^(?:\.[a-z0-9]{1,14}|other|none)$/.test(v.extension)&&integer(v.count)&&v.count>0&&!used.has(v.extension),"estensione non valida.");used.add(v.extension);sum+=v.count;}
 yes(Number.isSafeInteger(sum)&&sum===x.files,"conteggi incoerenti.");
 return structuredClone(x);
}
function search(entries,query="",category="all"){
 yes(typeof query==="string"&&query.length<=160&&(category==="all"||cats.includes(category)),"ricerca non valida.");
 const terms=norm(query).match(/[a-z0-9_]+/g)||[];
 if(query.trim()&&!terms.length)return {status:"NON_SO",entries:[]};
 const out=entries.filter(x=>(category==="all"||x.category===category)&&terms.every(t=>norm([x.title,x.category,x.summary,x.limits,x.id].join(" ")).includes(t)));
 return {status:out.length?"RIFERIMENTI_NON_ATTESTANTI":"NON_SO",entries:out};
}
return Object.freeze({base,local,inventory,search,categories:Object.freeze(cats.slice())});
})();
if(typeof module!=="undefined"&&module.exports)module.exports=SAPIENS;
