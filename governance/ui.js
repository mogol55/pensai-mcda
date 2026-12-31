/* Governance reference only. Nothing here participates in RC4. */
function renderGovernance(){
 const p=panel("PENSAI GOVERNANCE · registro",notice("Conformità non determinata · non certificato · nessuna autorizzazione al rilascio o all'esecuzione."));
 const C=GOV_CATALOG.controls, counts=Object.fromEntries(["TECHNICAL","PARTIAL","OPEN"].map(s=>[s,C.filter(c=>c.baseline===s).length]));
 const labels={TECHNICAL:"Evidenza tecnica circoscritta",PARTIAL:"Parziale",OPEN:"Aperto"};
 p.append(el("p",C.length+" controlli di riferimento · "+counts.TECHNICAL+" evidenze tecniche · "+counts.PARTIAL+" parziali · "+counts.OPEN+" aperti. Tutti richiedono valutazione di applicabilità e revisione umana.","hint"));
 const fw=el("select");fw.setAttribute("aria-label","Framework governance");
 for(const [v,t] of [["all","Tutti"],["AI Act","AI Act UE"],["NIST","NIST AI RMF"],["ISO 42001","ISO/IEC 42001"],["ISO 23894","ISO/IEC 23894"],["OECD","OECD"],["GDPR","GDPR"]]){const o=el("option",t);o.value=v;fw.append(o);}
 const st=el("select");st.setAttribute("aria-label","Stato governance");
 for(const [v,t] of [["all","Tutti gli stati"],...Object.entries(labels)]){const o=el("option",t);o.value=v;st.append(o);}
 const out=el("div");out.id="governanceResults";out.setAttribute("aria-live","polite");out.style.overflowWrap="anywhere";
 const update=()=>{out.replaceChildren();const rows=C.filter(c=>(fw.value==="all"||c.references.some(r=>r.startsWith(fw.value)))&&(st.value==="all"||c.baseline===st.value));
  out.append(el("p",rows.length+" controlli corrispondenti","hint"));
  for(const c of rows){const d=el("details");d.append(el("summary",c.id+" · "+c.title+" — "+labels[c.baseline]),el("p",c.references.join(" · "),"hint"),el("p",c.completion),el("p","Ruolo proposto: "+c.role+" · evidenze Git: "+(c.evidence.join(", ")||"nessuna"),"hint"));out.append(d);}
 };
 fw.addEventListener("change",update);st.addEventListener("change",update);p.append(fw,st,out);update();
 p.append(el("p",GOV_RISKS.risks.length+" rischi da valutare. Registro e dossier compilabili tramite CLI locale; nessun esito di conformità è calcolato.","hint"));
 return p;
}
