/* Strictly local consultation; never interpreted as decision evidence. */
const STS=(()=>{
 const keys=(o,ks)=>o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join("|")===ks.split(" ").sort().join("|");
 const safe=(s,n)=>typeof s==="string"&&Array.from(s).length>0&&Array.from(s).length<=n&&!/[\p{C}<>]/u.test(s);
 const count=(n,max)=>Number.isSafeInteger(n)&&n>=0&&n<=max;
 function validate(o,m,sha){
  const sources=new Map(m.semantic.map(x=>[x.language,x.source_id]));
  const fail=()=>{throw Error("Pacchetto STS non conforme");};
  if(!keys(o,"format status manifest_sha256 query language lexical_present match_count matches related_count related")||o.format!=="PENSAI_LOGOS_STS_QUERY_1.1"||o.status!=="LOCAL_UNREVIEWED"||o.manifest_sha256!==sha||!safe(o.query,160)||!o.query.trim()||!sources.has(o.language)||(o.language==="it"?typeof o.lexical_present!=="boolean":o.lexical_present!==null)||!count(o.match_count,m.aggregate.indexed_senses)||!count(o.related_count,m.aggregate.indexed_senses)||!Array.isArray(o.matches)||!Array.isArray(o.related)||o.matches.length!==Math.min(o.match_count,20)||o.related.length!==Math.min(o.related_count,60))fail();
  const ids=new Set(), anchors=new Set();
  function record(r){
   if(!keys(r,"id language lemma anchor source")||!safe(r.id,240)||!safe(r.lemma,200)||!safe(r.source,80)||sources.get(r.language)!==r.source||!(r.anchor===null||(typeof r.anchor==="string"&&/^i[0-9]{1,12}$/.test(r.anchor)))||ids.has(r.id))fail();
   ids.add(r.id);
  }
  for(const r of o.matches){record(r);if(r.language!==o.language)fail();if(r.anchor)anchors.add(r.anchor);}
  for(const r of o.related){record(r);if(r.language===o.language||!anchors.has(r.anchor))fail();}
  return o;
 }
 return {validate};
})();
if(typeof module!=="undefined")module.exports=STS;
