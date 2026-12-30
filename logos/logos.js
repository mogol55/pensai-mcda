/* Read-only consultation. No RC4 payloads, network, storage or inferred equivalence. */
const LOGOS=(()=>{
 const FORMAT="PENSAI_LOGOS_LOCAL_LEXICON_1.0", SHA="53a194faff7457e262287d3b49c51642d7b68617ad1aa53f9d7a035b5a61805f";
 const norm=s=>typeof s==="string"?s.trim().toLowerCase().normalize("NFC"):"";
 const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
 const keys=(o,expected)=>o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join("|")===expected.slice().sort().join("|");
 function local(x){
  if(!keys(x,["format","status","source_sha256","count","forms"])||x.format!==FORMAT||x.status!=="LOCAL_UNREVIEWED"||x.source_sha256!==SHA||!Number.isInteger(x.count)||x.count<1||x.count>100000||!Array.isArray(x.forms)||x.forms.length!==x.count)throw Error("LOGOS: pacchetto non valido");
  const result=new Set();
  for(const s of x.forms){
   if(typeof s!=="string"||[...s].length>128||s!==norm(s)||!/^\p{L}+(?:[-'’ ]\p{L}+)*$/u.test(s)||result.has(s))throw Error("LOGOS: forma non valida o duplicata");
   result.add(s);
  }return result;
 }
 function search(cat,q,lang="all"){
  const n=norm(q);if(!n||n.length>160)return [];
  if(!["all","it","en","es"].includes(lang))return [];
  return cat.concepts.filter(c=>norm(c.code)===n||Object.entries(c.labels).some(([k,v])=>(lang==="all"||k===lang)&&norm(v).includes(n)));
 }
 function links(cat,code){return cat.relations.filter(r=>r.from===code||r.to===code);}
 function presence(set,q){return set&&set.has(norm(q))?"FORMA_PRESENTE_NON_VALIDATA":"NON_SO";}
 return Object.freeze({local,search,links,presence});
})();
if(typeof module!=="undefined")module.exports=LOGOS;
