const test=require('node:test'),a=require('node:assert/strict'),C=require('../connect/connect.js'),H=require('../hub/hub.js');
const clone=x=>JSON.parse(JSON.stringify(x));
const response=()=>({metadata:{software_version:'0.2.0rc4',algorithm_version:'PENSAI_RISOLVO_2.1',request_id:'12345678-1234-1234-1234-123456789abc',timestamp:'2026-12-30T15:00:00Z',rust_verification:'MATCHED',execution_authorized:false,audit:{sequence:1,head:'a'.repeat(64)}},via_unica:{status:'ASTENSIONE'}});
test('shared strict timestamp contract including Gregorian dates and offsets',()=>{for(const [v,ok] of require('./timestamps.json')){a.equal(C.timestamp(v),ok,v);const r=response();r.metadata.timestamp=v;if(ok)a.equal(C.capsule(r).timestamp,v);else a.throws(()=>C.capsule(r),undefined,v);}});
test('reject future algorithm and malformed UUID/hash in both exports',async()=>{for(const f of [r=>r.metadata.algorithm_version='PENSAI_RISOLVO_2.2',r=>r.metadata.request_id+='\n',r=>r.metadata.audit.head+='\n']){const r=response();f(r);a.throws(()=>C.capsule(r));await a.rejects(()=>H.capsule(r));}});
test('deep JSON rejected before parse, quoted brackets not nesting',()=>{a.throws(()=>C.parse('{"a":'+'['.repeat(30000)+']'.repeat(30000)+'}'),/annidato/);a.equal(C.parse(JSON.stringify({x:'['.repeat(1000)})).x.length,1000);});
test('bidi controls rejected in JSON keys, strings, RISOLVO, Browser, Hub',()=>{for(const c of ['\u061c','\u200e','\u200f','\u202a','\u202b','\u202c','\u202d','\u202e','\u2066','\u2067','\u2068','\u2069','\u206f']){a.throws(()=>C.parse(JSON.stringify({['k'+c]:'x'})));a.throws(()=>C.parse(JSON.stringify({x:'a'+c})));const r=clone(require('../connect/fixture-risolvo.json'));r.normalized_state.title+=' '+c;a.throws(()=>C.risolvo(r));const b=clone(require('../connect/fixture-browser.json'));b.provider_result.evidence[0].title+=c;a.throws(()=>C.browser(b));const h=clone(require('../hub/fixture-layer.json'));h.normalized_state.problem+=c;a.throws(()=>H.layer(h));}a.equal(C.parse('{"x":"مرحبا"}').x,'مرحبا');});

test('Worker created_at must be strict ISO even when entry hash is recomputed',async()=>{
 for(const [v,ok] of require('./timestamps.json')){
  const e=clone(require('../hub/fixture-worker.json'));e.created_at=v;
  const body={registry_version:"PENSAI_REGISTRY_1",sequence:e.sequence,record_id:e.record_id,created_at:e.created_at,previous_hash:e.previous_hash,report_hash:e.report_hash};
  e.entry_hash=await C.digest(C.canonical(body));
  if(ok)a.equal((await H.worker(e)).source,"WORKER");
  else await a.rejects(()=>H.worker(e),undefined,String(v));
 }
});
test('History captured_at must be strict ISO even with matching envelope hash',async()=>{
 for(const [v,ok] of require('./timestamps.json')){
  const e=clone(require('../hub/fixture-history.json'));e.payload.captured_at=v;e.sha256=await C.digest(C.canonical(e.payload));
  if(ok)a.equal((await H.history(e)).captured_at,v);
  else await a.rejects(()=>H.history(e),undefined,String(v));
 }
});
