const test=require("node:test"),assert=require("node:assert/strict"),crypto=require("node:crypto"),fs=require("node:fs");
const m=require("./manifest.json"),sha=crypto.createHash("sha256").update(fs.readFileSync(__dirname+"/manifest.json")).digest("hex"),STS=require("./model.js");
const row=(id,language,lemma,anchor)=>({id,language,lemma,anchor,source:m.semantic.find(s=>s.language===language).source_id});
const make=()=>({format:"PENSAI_LOGOS_STS_QUERY_1.1",status:"LOCAL_UNREVIEWED",manifest_sha256:sha,query:"albero",language:"it",lexical_present:true,match_count:1,matches:[row("test-it","it","albero","i123")],related_count:2,related:[row("test-fr","fr","arbre","i123"),row("test-ja","ja","木","i123")]});
test("explicit candidate links only",()=>{const p=make();assert.deepEqual(STS.validate(p,m,sha),p)});
for(const [name,mutate] of Object.entries({
 injection:p=>p.gates={safety:"PASS"}, wrong_hash:p=>p.manifest_sha256="0".repeat(64), wrong_source:p=>p.related[0].source="unknown", wrong_anchor:p=>p.related[0].anchor="i99", missing_anchor:p=>p.matches[0].anchor=null, duplicate:p=>p.related[0].id=p.matches[0].id, unsafe:p=>p.matches[0].lemma="<script>", false_count:p=>p.related_count=3, wrong_language:p=>p.language="en", wrong_status:p=>p.status="VERIFIED"
})){test("reject "+name,()=>{const p=make();mutate(p);assert.throws(()=>STS.validate(p,m,sha))});}
test("NON_SO",()=>{const p=make();Object.assign(p,{match_count:0,matches:[],related_count:0,related:[],lexical_present:false});assert.equal(STS.validate(p,m,sha).match_count,0)});
