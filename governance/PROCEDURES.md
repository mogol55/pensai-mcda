# Procedure proposte per l'adozione umana — v1.0

**Stato: BOZZA NON APPROVATA**. Perimetro pilota sintetico locale, nessuna decisione reale vincolante. Gli artefatti qui descritti devono essere prodotti, verificati e approvati da responsabili competenti; nessuna scadenza normativa viene inferita automaticamente.

| Procedura | Ruolo incaricato da nominare | Evidenza da conservare separatamente | Criterio di completamento |
|---|---|---|---|
| P01 Perimetro, destinazione e ruoli | titolare / legale | scheda sistema e componenti, ruoli, versioni, casi consentiti/vietati, classificazione per uso, fonti giuridiche vigenti | revisione documentata di applicabilità AI Act, dipendenze, GPAI, demo e GDPR; nessun uso non valutato |
| P02 Politica e competenze | titolare / formazione | politica approvata, matrice RACI, programma competenze, attestazioni e riesame | responsabilità non ambigue, risorse, supervisori formati e testati; separazione dei compiti |
| P03 Rischi e impatti | rischio / privacy / legale | registro con pericolo, soggetti, condizioni, cause, misure, evidenze, residuo, decisione; valutazione diritti e DPIA se applicabili | ogni rischio valutato con criteri approvati, misura verificata, residuo esaminato da autorità competente; trattamento o stop |
| P04 Dati e fonti | dati / privacy | inventario sorgenti, licenze, scopi, base, qualità, copertura, gruppi esposti, aggiornamenti, conservazione | fonti autorizzate; lacune e bias testati su scenari rappresentativi; nessuna equivalenza LOGOS/STS non dimostrata |
| P05 Supervisione e contestazione | titolare / revisori | istruzioni, identità verificate fuori registro, poteri, risorse, log di revisione e prove | supervisore può rifiutare, fermare, correggere e riesaminare; test di automation bias e comprensibilità; mai autorizzazione dal motore |
| P06 Validazione tecnica | engineering / assurance | test lockfile, suite, metriche, analisi sensibilità, test perimetrali e condizioni di non utilizzo | test numerici, rappresentativi, avversari e accessibilità; criteri per uso e limiti approvati; regressioni riproducibili |
| P07 Cybersicurezza e supply chain | sicurezza | threat model, inventario/SBOM, vulnerabilità, accessi, backup, ancoraggio, recovery, fornitori | test ripristino, accessi minimi, remediation, audit autenticato secondo modello di fiducia; nessun rilascio se rischio ingiustificato |
| P08 Privacy | titolare trattamento / privacy | mappa trattamenti, basi giuridiche, informative, accordi, tempi, procedure diritti, trasferimenti e DPIA | applicabilità documentata; nessun dato non necessario; controllo accessi e prova gestione richieste; consultazione se necessaria |
| P09 Incidenti e monitoraggio | titolare / sicurezza / privacy | piano metriche, reclami, anomalie, incidenti, decisioni di sospensione, comunicazioni | soglie monitorate; triage, contenimento, conservazione sicura, valutazione notifiche e scadenze applicabili da incaricati; esercitazione |
| P10 Cambiamenti e ritiro | engineering / titolare | commit, manifest, diff, test, approvazioni, rollback e piano fine vita | riscontro dell'impatto su perimetro/obblighi, approvazione umana, arresto/rollback verificato; conservazione o cancellazione legittima |
| P11 Audit e riesame | assurance / direzione | programma indipendente, verbali, finding e azioni correttive, chiusura verificata | riesami periodici e ad ogni modifica materiale; evidenza esterna quando richiesta; nessuna certificazione presunta |
| P12 Conformità e messa in servizio | legale / titolare | dossier completo, documenti, procedure e autorità/organismi pertinenti, dichiarazioni, registrazione se applicabili | tutte le condizioni realmente applicabili verificate con fonti aggiornate; decisione separata del soggetto competente, non dal tool |

## Criteri ordinali proposti, da deliberare

Severità 1 trascurabile, 2 limitata, 3 significativa, 4 grave, 5 critica. Likelihood 1 remota, 2 poco plausibile, 3 plausibile, 4 probabile, 5 frequente. Non sono probabilità validate. Valutare impatto, diritti fondamentali e persone vulnerabili indipendentemente dal prodotto; non compensare un danno inaccettabile. Non valutato significa sospeso. Dopo mitigazione, registrare nuovamente entrambe le dimensioni, motivazione, evidenza e revisore; nessuna accettazione automatica.

## Condizioni di sospensione

Fermare il pilot se integrità o test falliscono, se una valutazione esce dal perimetro, se emergono dati personali non autorizzati o sospetti incidenti, non conformità, danni o conflitti. Preservare evidenze senza divulgarle, isolare la causa, informare il responsabile designato, valutare gli obblighi di notifica, ripristinare solo previa verifica e approvazione. Una CI verde non legitima una decisione ad alto impatto.

## Frequenze iniziali proposte

Prima del pilot e ad ogni modifica sostanziale: perimetro, rischi, licenze e valutazione applicabilità. Prima di ogni release: test, sicurezza, dossier e gate umano. Durante un pilot attivo: triage su ogni segnale, verifica almeno mensile delle anomalie; riesame organizzativo almeno annuale se proporzionato. Sono proposte operative e non termini legali. Adeguare ad ambito reale, norme vigenti e rischio.

## Copertura e prova

I controlli G01–G36 mappano le procedure sopra; il digest del dossier non sostituisce gli artefatti, l'identità o la firma. I ruoli sono funzioni da assegnare, non persone effettivamente nominate. Per ciascun controllo usare una decisione di applicabilità motivata e verificata; consultare le fonti integrali e tenere un registro per obbligo applicabile. Le clausole ISO e i sottocontrolli NIST richiedono un mapping dettagliato da parte di un revisore con le edizioni pertinenti. Queste procedure non soddisfano da sole i requisiti.
