/* Local memory only; never writes decision state. */
let logosBank=null,logosQuery="",logosLanguage="all",logosGeneration=0;
function clearLogos(){logosBank=null;logosQuery="";logosLanguage="all";logosGeneration++;}
function renderLogos(){
 const p=panel("PENSAI LOGOS · laboratorio",notice("101 concetti con codici stabili · IT/EN in revisione · ES sperimentale. Relazioni proposte, non inferenze né traduzioni certificate. Nessun dato entra in RC4."));
 p.append(el("p","101/101 codici conformi al registro · 33 schede senza note bilingui · 57 relazioni proposte · 10 etichette ES non validate.","hint"));
 const q=el("input");q.type="search";q.maxLength=160;q.value=logosQuery;q.setAttribute("aria-label","Cerca concetti LOGOS");q.placeholder="Cerca: rischio, risk, riesgo, PEN-0023";
 const sel=el("select");sel.setAttribute("aria-label","Lingua LOGOS");
 for(const [v,t] of [["all","Tutte le lingue"],["it","Italiano"],["en","English"],["es","Español (proposte)"]]){const o=el("option",t);o.value=v;sel.append(o);}sel.value=logosLanguage;
 const out=el("div");out.id="logosResults";out.setAttribute("aria-live","polite");out.style.overflowWrap="anywhere";
 const update=()=>{
  logosQuery=q.value;logosLanguage=sel.value;out.replaceChildren();
  const r=LOGOS.search(LOGOS_CATALOG,q.value,sel.value);
  out.append(el("p",r.length?r.length+" concetti corrispondenti · IN_REVIEW":"NON_SO · nessun concetto corrispondente; niente inferenze.","hint"));
  if(logosBank&&q.value.trim())out.append(el("p","Lessico locale: "+LOGOS.presence(logosBank,q.value),"hint"));
  for(const c of r){const d=el("details");d.append(el("summary",c.code+" · "+c.labels.it+" / "+c.labels.en),el("p","Dominio: "+c.domain+" · IN_REVIEW"),el("p",c.review),el("p",c.notes_present?"Note bilingui presenti nella fonte.":"Note bilingui mancanti.","hint"));
   if(c.labels.es)d.append(el("p","ES (proposta non validata): "+c.labels.es,"hint"));
   for(const rel of LOGOS.links(LOGOS_CATALOG,c.code)){const other=LOGOS_CATALOG.concepts.find(x=>x.code===(rel.from===c.code?rel.to:rel.from));d.append(el("p",rel.from+" → "+rel.to+" · "+rel.type+" · "+other.labels.it+" · PROPOSED","hint"));}
   out.append(d);
  }
 };
 q.addEventListener("input",update);sel.addEventListener("change",update);p.append(q,sel,out);update();
 const file=el("input");file.type="file";file.accept=".json,application/json";file.id="logosLocalImport";file.setAttribute("aria-label","Lessico recuperato LOGOS (JSON locale)");
 const info=el("p",logosBank?logosBank.size+" forme locali non validate; non sono concetti né traduzioni.":"Nessun lessico locale caricato.","hint");info.setAttribute("aria-live","polite");
 file.addEventListener("change",async()=>{
  const f=file.files&&file.files[0];file.value="";if(!f)return;
  const rev=revision, gen=++logosGeneration;
  try{
   if(f.size>4000000)throw Error("Dimensione eccessiva");
   const obj=JSON.parse(await f.text());const bank=LOGOS.local(obj);
   if(rev!==revision||gen!==logosGeneration||running)return;
   if(!window.confirm("Consultare le forme locali? Provenienza e diritti non attestati. Non usare dati personali."))return;
   logosBank=bank;render();
  }catch{if(rev===revision&&gen===logosGeneration&&!running)info.textContent="LOGOS: pacchetto rifiutato.";}
 });
 p.append(el("p","Lessico locale recuperato (JSON)","hint"),file,info);
 if(logosBank)p.append(button("Rimuovi lessico LOGOS","small",()=>{clearLogos();render();}));
 p.append(el("p","Nessun caricamento esterno, salvataggio automatico, modifica a criteri, gate o audit. Le forme non provano significati; i diritti del corpus restano da accertare.","hint"));
 return p;
}
