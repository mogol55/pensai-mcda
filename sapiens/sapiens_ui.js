/* No interaction with case state, request, evidence, localStorage or fetch. */
let sapiensLocal=[],sapiensInventory=null,sapiensQuery="",sapiensCategory="all";
function clearSapiens(){sapiensLocal=[];sapiensInventory=null;sapiensQuery="";sapiensCategory="all";}
const sapiensBase=SAPIENS.base(SAPIENS_CATALOG);
function renderSapiens(){
 const p=panel("PENSAI SAPIENS · laboratorio",notice("Consultazione del patrimonio conoscitivo. Le schede sono sintesi con provenienza, non fonti verificate né gate RC4. Nessuna modifica alla decisione o alla memoria del motore."));
 p.append(renderValidation());
 p.append(el("p","36 fonti documentali censite · 2.230 record del manifest storico · pubblicazione integrale bloccata.","hint"));
 const q=el("input");q.type="search";q.maxLength=160;q.id="sapiensQuery";q.value=sapiensQuery;q.setAttribute("aria-label","Cerca riferimenti SAPIENS");q.placeholder="Cerca: provenienza, Pareto, incertezza...";
 const s=el("select");s.setAttribute("aria-label","Categoria SAPIENS");
 for(const v of ["all",...SAPIENS.categories]){const o=el("option",v==="all"?"Tutte le categorie":v);o.value=v;s.append(o);}s.value=sapiensCategory;
 const output=el("div");output.setAttribute("aria-live","polite");output.id="sapiensResults";output.style.overflowWrap="anywhere";
 const update=()=>{
  sapiensQuery=q.value;sapiensCategory=s.value;output.replaceChildren();
  const r=SAPIENS.search([...sapiensBase,...sapiensLocal],sapiensQuery,sapiensCategory);
  output.append(el("p",r.status==="NON_SO"?"NON_SO · nessun riferimento pertinente nel catalogo; acquisire e verificare altre fonti.":r.entries.length+" riferimenti consultivi; non sono evidenze RC4.","hint"));
  for(const item of r.entries){const d=el("details");d.append(el("summary",item.title+" · "+item.status),el("p",item.summary),el("p","Limite: "+item.limits,"hint"),el("p","Impronta della fonte dichiarata: "+item.sha256,"hint"),el("p",SAPIENS_VALIDATION.label(sapiensValidation,item.id),"hint"));output.append(d);}
 };
 q.addEventListener("input",update);s.addEventListener("change",update);p.append(q,s,output);update();
 p.append(connectFile("Inventario aggregato locale (JSON)",(data,hash,start)=>{
  if(start!==revision||running)return;const x=SAPIENS.inventory(data);if(!window.confirm("Mostrare soltanto i conteggi dell’inventario locale? Nessun contenuto entra in RC4."))return;
  sapiensInventory=x;render();
 },"sapiensInventoryImport"));
 if(sapiensInventory)p.append(el("p","Inventario locale dichiarato: "+sapiensInventory.files+" file, "+sapiensInventory.text_candidates+" candidati testuali, "+sapiensInventory.skipped+" elementi non ispezionati.","notice"));
 p.append(connectFile("Schede locali revisionate (JSON)",(data,hash,start)=>{
  if(start!==revision||running)return;const x=SAPIENS.local(data);
  if(x.some(a=>sapiensBase.some(b=>a.id===b.id)))throw Error("SAPIENS: una scheda locale non può sovrascrivere il catalogo.");
  if(!window.confirm("Consultare le schede locali? La revisione, i diritti e la privacy sono dichiarati, non verificati. Non usare dati personali."))return;
  sapiensLocal=x;render();
 },"sapiensLocalImport"));
 if(sapiensLocal.length||sapiensInventory)p.append(button("Rimuovi riferimenti locali","small",()=>{sapiensLocal=[];sapiensInventory=null;render();}));
 p.append(el("p","Non inserire dati personali. I dati locali restano in memoria della pagina, non diventano fonti RC4 e non sono conservati automaticamente.","hint"));
 return p;
}
