const sapiensValidation=SAPIENS_VALIDATION.parse(SAPIENS_VALIDATION_REPORT,sapiensBase);
function renderValidation(){
 const r=sapiensValidation,p=panel("Validazione documentale · snapshot "+r.date,notice("Integrità, ancore testuali e raggiungibilità non dimostrano verità, autenticità o diritti. Nessuna pubblicazione integrale; nessun gate RC4."));
 const n=r.sources.filter(x=>x.status==="HASH_MATCH").length, a=r.sources.reduce((s,x)=>s+x.anchors_matched,0), total=r.sources.reduce((s,x)=>s+x.anchor_count,0);
 p.append(el("p",n+"/"+r.sources.length+" impronte delle fonti confermate · "+a+"/"+total+" ancore testuali riscontrate.","hint"));
 p.append(el("p","Manifest storico: "+(r.manifest.statuses.HASH_MATCH||0)+"/"+r.manifest.records+" impronte corrispondenti; "+(r.manifest.statuses.MISSING||0)+" mancanti.","hint"));
 if(r.triage){const t=r.triage;p.append(el("p",t.files+" file censiti · "+t.hashed_text_files+" testi sottoposti a triage · "+(t.statuses.QUARANTINE||0)+" quarantena · "+(t.statuses.EDITORIAL_REVIEW_REQUIRED||0)+" revisione editoriale.","hint"));}
 else p.append(el("p","Triage esteso in attesa di risultato; nessun conteggio attribuito.","hint"));
 p.append(el("p","Fonti esterne: "+r.external.filter(x=>x.http===200).length+"/"+r.external.length+" risposte HTTP 200. Nessuna verifica semantica dei contenuti o dei dati esterni.","hint"));
 return p;
}
