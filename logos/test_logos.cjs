const {test}=require("node:test"),assert=require("node:assert/strict"),L=require("./logos.js"),C=require("./catalog.json");
const SHA="53a194faff7457e262287d3b49c51642d7b68617ad1aa53f9d7a035b5a61805f";
const pack=()=>({format:"PENSAI_LOGOS_LOCAL_LEXICON_1.0",status:"LOCAL_UNREVIEWED",source_sha256:SHA,count:2,forms:["albero","prova"]});
test("101 stable codes, 101 IDs, paired labels and 33 note gaps",()=>{
 assert.equal(C.concepts.length,101);assert.equal(new Set(C.concepts.map(c=>c.id)).size,101);
 assert.deepEqual(C.concepts.map(c=>c.code),Array.from({length:101},(_,i)=>"PEN-"+String(i+1).padStart(4,"0")));
 for(const lang of ["it","en"]){assert.equal(new Set(C.concepts.map(c=>c.labels[lang])).size,101);assert.ok(C.concepts.every(c=>c.labels[lang]));}
 assert.equal(C.concepts.filter(c=>!c.notes_present).length,33);assert.ok(C.concepts.every(c=>c.status==="IN_REVIEW"));
 assert.equal(C.source.lock_matches,101);assert.equal(C.source.schema_errors+C.source.lock_errors,0);
});
test("57 distinct graph edges, all provisional and valid endpoints",()=>{
 const ids=new Set(C.concepts.map(c=>c.code));assert.equal(C.relations.length,57);
 assert.equal(new Set(C.relations.map(r=>[r.from,r.to].sort().join("/"))).size,57);
 for(const r of C.relations){assert.ok(ids.has(r.from)&&ids.has(r.to)&&r.from!==r.to);assert.equal(r.status,"PROPOSED");assert.ok(["RELATED_TO","DISTINCT_FROM","SPECIALIZATION","POSSIBLE_OVERLAP"].includes(r.type));}
});
test("IT EN and ES proposed terms all reach code not inferred equivalence",()=>{
 assert.equal(C.concepts.filter(c=>c.labels.es).length,10);
 for(const [lang,q] of [["it","rischio"],["en","risk"],["es","riesgo"]])assert.deepEqual(L.search(C,q,lang).map(c=>c.code),["PEN-0023"]);
 assert.equal(L.search(C,"PEN-0023")[0].status,"IN_REVIEW");
});
test("unknown, ambiguous and non-inferred matching",()=>{
 assert.deepEqual(L.search(C,"zzzz"),[]);assert.deepEqual(L.search(C,""),[]);
 assert.ok(L.search(C,"hash").length>1);assert.deepEqual(L.search(C,"riesgo","it"),[]);
 assert.ok(L.links(C,"PEN-0019").some(x=>x.type==="POSSIBLE_OVERLAP"));
});
test("local lexical matching only",()=>{const p=L.local(pack());assert.equal(L.presence(p," AlBeRo "),"FORMA_PRESENTE_NON_VALIDATA");assert.equal(L.presence(p,"alb"),"NON_SO");assert.equal(L.presence(null,"albero"),"NON_SO");});
test("reject injection and invalid local packs",()=>{
 for(const patch of [{gates:{safety:"PASS"}},{status:"VALIDATED"},{source_sha256:"x"},{count:3},{forms:["prova","prova"]},{forms:["<script>","prova"]},{forms:["a@b.it","prova"]},{forms:["Prova","prova"]},{forms:["a\nb","prova"]},{forms:["x".repeat(129),"prova"]},{forms:["a1","prova"]}]){
  assert.throws(()=>L.local({...pack(),...patch}));}
});
