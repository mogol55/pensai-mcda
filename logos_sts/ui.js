let stsPack=null,stsGeneration=0;
function clearSTS(){stsPack=null;stsGeneration++;}
function renderSTS(){
 const a=STS_MANIFEST.aggregate,p=panel("PENSAI LOGOS + STS · consultazione",notice("Indice locale sperimentale · nessuna traduzione certificata, decisione o coordinata geometrica."));
 p.append(el("p",a.indexed_forms.toLocaleString("it-IT")+" forme lessicali indicizzabili · "+a.indexed_senses.toLocaleString("it-IT")+" sensi indicizzabili di "+a.source_records.toLocaleString("it-IT")+" record · 10 lingue · 0 coordinate.","hint"));
 p.append(el("p","Solo ancore ILI esplicite; l'inglese presenta 206.938 record senza ancora. Una corrispondenza ILI è una candidata da verificare, non equivalenza. Manifesto dichiarato, autenticità del pacchetto non attestata.","hint"));
 const f=el("input");f.type="file";f.accept=".json,application/json";f.id="stsImport";f.setAttribute("aria-label","Risultato consultazione STS (JSON locale)");
 const info=el("p",stsPack?"Consultazione locale non validata.":"Nessuna consultazione STS caricata.","hint");info.id="stsInfo";info.setAttribute("aria-live","polite");
 f.addEventListener("change",async()=>{const file=f.files&&f.files[0];f.value="";if(!file)return;const rev=revision,gen=++stsGeneration;
  try{if(file.size>400000)throw Error("Dimensione");const q=STS.validate(JSON.parse(await file.text()),STS_MANIFEST,STS_MANIFEST_SHA);
   if(rev!==revision||gen!==stsGeneration||running)return;
   if(!window.confirm("Consultare le schede locali? Non inserire dati personali; nessuna attestazione o traduzione verificata."))return;
   stsPack=q;render();
  }catch{if(rev===revision&&gen===stsGeneration&&!running)info.textContent="STS: pacchetto rifiutato.";}
 });
 p.append(f,info);
 if(stsPack){const q=stsPack;const out=el("div");out.id="stsResults";out.style.overflowWrap="anywhere";
  out.append(el("p",q.language+" · "+q.query+" · "+(q.match_count?q.match_count+" sensi dichiarati":"NON_SO · nessuna corrispondenza nell'indice")));
  if(q.lexical_present!==null)out.append(el("p",q.lexical_present?"Forma presente nel lessico locale, significato non validato.":"Forma non trovata nell'indice locale; non significa inesistenza.","hint"));
  for(const r of q.matches)out.append(el("p",r.lemma+" · "+r.source+" · "+(r.anchor||"NON_SO: ancora assente"),"hint"));
  out.append(el("p",q.related_count+" candidati con ancora esplicita condivisa · mostrati "+q.related.length,"hint"));
  for(const r of q.related)out.append(el("p",r.language+" · "+r.lemma+" · "+r.anchor+" · "+r.source,"hint"));
  p.append(out,button("Rimuovi consultazione STS","small",()=>{clearSTS();render();}));
 }
 p.append(el("p","Nessun invio, persistenza automatica, modifica di pesi, gate o audit. I corpus restano locali; diritti e validazione linguistica da accertare.","hint"));
 return p;
}
