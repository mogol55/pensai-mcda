/* Local dossier shape validation; never authenticates the document or its claims. */
const NAV=(()=>{
 const exact=(o,ks)=>o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join("|")===ks.split(" ").sort().join("|");
 const hex=x=>typeof x==="string"&&/^[a-f0-9]{64}$/.test(x);
 const text=(x,n)=>typeof x==="string"&&Array.from(x).length<=n&&!/[\p{C}<>]/u.test(x);
 const int=(x,lo,hi)=>Number.isInteger(x)&&x>=lo&&x<=hi;
 const fail=()=>{throw Error("Dossier Navigator non conforme");};
 function url(s){
  if(typeof s!=="string"||s.length>1024||!/^https:\/\/[a-z0-9.-]+\/[A-Za-z0-9._~/-]*$/.test(s))fail();
  const x=new URL(s);
  if(!/^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(x.hostname)||/\.(local|internal|localhost|test|invalid|onion|home|arpa)$/.test(x.hostname)||x.pathname.includes("//")||x.href!==s)fail();
  return x;
 }
 function validate(o){
  if(!exact(o,"format status index_sha256 query_term_count matched_count sources distinct_hosts distinct_content_hashes independence verification decision_authorized")||o.format!=="PENSAI_NAVIGATOR_SOURCES_1.0"||o.status!=="UNVERIFIED_CONTENT"||!hex(o.index_sha256)||!int(o.query_term_count,1,12)||!int(o.matched_count,0,12)||!Array.isArray(o.sources)||o.sources.length!==Math.min(o.matched_count,8)||o.independence!=="NOT_ESTABLISHED"||o.verification!=="DECLARED_HTTPS_AND_FINGERPRINT_ONLY"||o.decision_authorized!==false)fail();
  const urls=new Set(),hosts=new Set(),hashes=new Set();
  for(const s of o.sources){
   if(!exact(s,"url requested_url redirects host title retrieved_at content_type body_sha256 body_bytes")||!Array.isArray(s.redirects)||s.redirects.length>3||!text(s.title,160)||!hex(s.body_sha256)||!int(s.body_bytes,0,524288)||!["text/html","text/plain"].includes(s.content_type)||typeof s.retrieved_at!=="string"||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00$/.test(s.retrieved_at)||!Number.isFinite(Date.parse(s.retrieved_at))||new Date(s.retrieved_at).toISOString().slice(0,19)!==s.retrieved_at.slice(0,19))fail();
   if(url(s.url).hostname!==s.host||urls.has(s.url))fail();url(s.requested_url);for(const r of s.redirects)url(r);
   if((s.redirects.length?s.redirects[0]!==s.requested_url:s.requested_url!==s.url)||new Set([...s.redirects,s.url]).size!==s.redirects.length+1)fail();
   urls.add(s.url);hosts.add(s.host);hashes.add(s.body_sha256);
  }
  if(o.distinct_hosts!==hosts.size||o.distinct_content_hashes!==hashes.size)fail();
  return o;
 }
 return {validate};
})();
if(typeof module!=="undefined")module.exports=NAV;
