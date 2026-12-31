let navDossier=null,navGeneration=0;
function clearNavigator(){navDossier=null;navGeneration++;}
function renderNavigator(){
 const p=panel("PENSAI NAVIGATOR · fonti",notice("Consultazione locale di un dossier dichiarato. Nessuna fonte è automaticamente vera, indipendente o ammessa come evidenza RC4."));
 const f=el("input");f.type="file";f.accept=".json,application/json";f.id="navigatorImport";f.setAttribute("aria-label","Dossier Navigator (JSON locale)");
 const info=el("p",navDossier?"Dossier locale non autenticato.":"Nessun dossier Navigator caricato.","hint");info.id="navigatorInfo";info.setAttribute("aria-live","polite");
 f.addEventListener("change",async()=>{const file=f.files&&f.files[0];f.value="";if(!file)return;const rev=revision,gen=++navGeneration;
  try{if(file.size>65536)throw Error("Dimensione");const q=NAV.validate(JSON.parse(await file.text()));
   if(rev!==revision||gen!==navGeneration||running)return;
   if(!window.confirm("Consultare il dossier Navigator? Nessuna verifica fattuale, indipendenza o attestazione automatica."))return;
   navDossier=q;render();
  }catch{if(rev===revision&&gen===navGeneration&&!running)info.textContent="NAVIGATOR: dossier rifiutato.";}
 });
 p.append(f,info);
 if(navDossier){const q=navDossier;const out=el("div");out.id="navigatorResults";out.style.overflowWrap="anywhere";
  out.append(el("p",q.matched_count?q.matched_count+" fonti corrispondenti nell'indice locale · mostrate "+q.sources.length:"NON_SO · nessuna fonte corrispondente nell'indice locale"));
  out.append(el("p",q.distinct_hosts+" host distinti · "+q.distinct_content_hashes+" contenuti distinti per impronta · indipendenza NON ACCERTATA.","hint"));
  for(const s of q.sources){const d=el("details");d.append(el("summary",s.title||s.host),el("p",s.url),el("p",s.retrieved_at+" · "+s.content_type+" · "+s.body_bytes+" byte","hint"),el("p","SHA-256 dichiarato: "+s.body_sha256,"hint"));out.append(d);}
  p.append(out,button("Rimuovi dossier Navigator","small",()=>{clearNavigator();render();}));
 }
 p.append(el("p","Il pannello non naviga né invia richieste: solo la CLI separata acquisisce fonti. URL mostrati come testo; contenuti, autenticità e autorizzazioni non entrano in RC4.","hint"));
 return p;
}
