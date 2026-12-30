# PensAI MCDA 0.2 UNIFICATO — release candidate RC2

**Integrazione effettuata**: nucleo matematico RC1 + governance originale PensAI Foundation 0.1. La versione RC2 supera i test automatici in ambiente isolato. Il collaudo sul PC Linux Mint e la verifica grafica nel browser restano necessari per dichiarare il rilascio operativo definitivo.

Questo pacchetto è una copia separata. Non modifica il backup, non installa software, non sposta database e non esegue azioni. Richiede Python 3.10+; test eseguiti su Python 3.12. Nessuna libreria esterna necessaria per l'uso (il controllo strutturale opzionale degli schemi usa jsonschema, se già installato).

## Avvio in Linux Mint

Estrarre lo ZIP in una cartella scrivibile, preferibilmente persistente, poi eseguire:

```bash
bash collauda.sh
bash avvia.sh
```

Aprire http://127.0.0.1:8766/ . La porta è differente dalla RC1 (8765). Premere "Carica esempio" e quindi "Valuta con governance". L'esempio e tutte le attestazioni precompilate sono **fittizi**. Per decisioni reali, compilare la policy e le attestazioni indipendenti; i gate nuovi sono UNKNOWN e le valutazioni sono vuote. Arrestare con Ctrl+C. Non esporre il server in rete: è un server locale di sviluppo, limitato a 127.0.0.1. Se PENSAI_API_TOKEN è impostato (minimo 32 caratteri ASCII senza spazi), l'API richiede l'header Bearer; l'interfaccia locale non gestisce token.

L'audit viene creato per impostazione predefinita nella directory corrente come pensai_mcda_02_audit.sqlite3 (permessi 0600 per file nuovi). **Non usare il database originale come destinazione.** Una cartella in /tmp è temporanea e può essere cancellata al riavvio: spostare/copiare il proprio audit in una posizione persistente autorizzata, conservando separatamente la testa della catena.

## CLI e API

```bash
python3 -m pensai --audit pensai_mcda_02_audit.sqlite3 decide examples/acquisto.json
python3 -m pensai --audit pensai_mcda_02_audit.sqlite3 audit-verify
```

Per controllare un'ancora esterna già registrata in un luogo fidato, passare il valore integrale alla seconda chiamata con `--expected-head IMPRONTA_SHA256`. La verifica legge il database in sola lettura. Non sostituire l'ancora quando la verifica fallisce.

- POST /v2/decisions: contratto unificato, unico percorso governato e auditato.
- POST /api/evaluate: alias dello stesso servizio, non un'eccezione ai gate.
- GET /v2/audit/verify: verifica locale senza scrivere.
- GET /health: disponibilità del server, non certificazione dell'integrità.
- La CLI `python3 -m pensai_app` è un alias per compatibilità con l'avvio RC1.
- `pensai_app.mcda.rank(request)` e `pensai_app.ensemble.robust_rank(request)` restano facciate diagnostiche pure: accettano il sotto-contratto scoring, non hanno autorità decisionale e non registrano audit. La UI e le due API non possono usarle per aggirare i gate.
- `pensai_app.real_decision.real_decision(request, audit_path)` chiama `pensai.service.process`. Nessun secondo percorso di decisione.
- `pensai.core.decide` è una funzione interna di calcolo della governance, priva di I/O; il servizio è il confine pubblico che rende obbligatorio l'audit prima di restituire l'esito.

## Architettura e regole

1. Decodifica JSON rigorosa: rifiuto duplicati, NaN, infinito, UTF-8 invalido e input oltre 1 MB.
2. Validazione stretta del contratto, criteri, scale, pesi, alternative e metadati.
3. Gate originali: logic, ethics, feasibility, uncertainty, revisability; gate evidence secondo la funzione originale `evidence_gate` (contraddizione => FAIL, evidenza incerta => UNKNOWN, almeno un supporto con attestazione dichiarata indipendente da proponente => PASS). Rischio e confidenza ignoti escludono l'opzione. Identificativi fonte/revisore sono pseudonimi dichiarati, non autenticati; fonti duplicate rilevate anche a differenza di maiuscole.
4. Unico nucleo `pensai_app/scoring.py`: scale fisse `unit` e `measured` combinabili; SAW con pesi normalizzati e sommati in ordine canonico con math.fsum. TOPSIS a ideale e anti-ideale fissi, solo concordanza diagnostica; non cambia esito o punteggio. Nessun fallback min-max relativo.
5. Le alternative escluse non ricevono punteggi. Se un voto è null per una alternativa altrimenti ammessa dai gate, il motore si astiene dall'intera classifica; se l'alternativa è già esclusa dai gate, il suo voto ignoto non blocca le altre. Chiave mancante o valore invalido => errore, anche se l'alternativa è esclusa.
6. Soglia minima obbligatoria di policy: sotto soglia => ASTENSIONE senza vincitore. La policy può dichiarare una soglia di zero, scelta permissiva che deve essere deliberata dal titolare umano. Parità entro 1e-9 rispetto al massimo => ASTENSIONE con motivo TIE e lista tied_ids. Il rischio e l'ID non sciolgono la parità; se si è contemporaneamente sotto soglia prevale il motivo BELOW_MINIMUM_SCORE, conservando tied_ids. Gli ID ordinano soltanto la visualizzazione.
7. I quattro trigger fondativi di revisione rimangono fissi e non aggirabili dal JSON: rischio > 0,7; punteggio < 0,4 (se raggiunge comunque il minimo MCDA); confidenza dichiarata < 0,4; priorità CRITICAL. Producono APPROVAZIONE_UMANA_RICHIESTA. Senza trigger e con un candidato univoco formale si ottiene RACCOMANDAZIONE. Non esiste un endpoint che approva o esegue un'azione. execution_authorized è sempre false.
8. Il servizio scrive un evento SQLite in transazione BEGIN IMMEDIATE, verificando prima la catena; al fallimento non restituisce alcun esito decisionale. HTTP restituisce 503 in caso di audit indisponibile o non integro. La scadenza rimane validata ma non influisce sull'esito (semantica temporale ancora da definire).

Gli output decisionali sono deterministici a pari input e policy. Timestamp, UUID di richiesta, numero evento e hash della catena sono metadati operativi intenzionalmente variabili. I valori sono binary64, non aritmetica decimale esatta. La normalizzazione usa rapporti razionali sui float convertiti per gestire intervalli estremi. I punteggi non sono arrotondati prima del confronto.

## Contratti

- contract/request.schema.json: richiesta governata. Contiene version, policy, case (title, objective, deadline, priority, proposer_id) e alternatives (id, name, values, gates, risk_level, confidence, evidence; source facoltativo e non attestante).
- contract/policy.schema.json: policy MCDA con version, minimum_score e criteria.
- contract/response.schema.json: risposta pubblica governata e auditata oppure errore.
- contract/scoring-request.schema.json e scoring-response.schema.json: solo calcolo diagnostico.
- examples/acquisto.json: esempio fittizio di richiesta governata.
- examples/calcolo.json: esempio per rank/robust_rank e tests/cases.json.
- I controlli semantici, inclusi duplicati e scale finite, sono nel codice e non delegati esclusivamente agli schemi.
- Limiti RC: max 50 alternative nel percorso governato (max 500 diagnostico), 100 criteri, 30 evidenze per alternativa, testi e input limitati.
- Non vi è conversione automatica dal formato Foundation 0.1 o dal MCDA relativo 0.1. Scale e soglie vanno deliberate prima della migrazione. Non si presume compatibilità con vecchi chiamanti.

## Audit, privacy e limiti di fiducia

Si riutilizzano la struttura SQLite e la catena SHA-256 del primo motore. I soli metadati ammessi: UUID generato, timestamp, versioni, hash della policy completa e della policy di scoring, soglia, stato, codici motivo, punteggio/rischio/confidenza, conteggi, trigger, concordanza. Nessun titolo, obiettivo, nominativo, ID opzione, fonte, reviewer, voto grezzo o testo personale viene copiato nell'evento. La redazione del primo motore sull'output è una riduzione di PII ovvie, non anonimizzazione completa. L'interfaccia non salva i dati in storage del browser, ma i dati inseriti sono visibili in memoria e nell'output; evitare PII, usare ID pseudonimi.

Una catena di hash **non è immutabile né autenticata**. La riscrittura completa o il troncamento possono produrre una nuova catena valida; il confronto con una testa esterna fidata li rende rilevabili. Il test copre tale distinzione. Non è stato aggiunto HMAC o un servizio di ancoraggio automatico perché mancano policy delle chiavi e infrastruttura fidata. Il digest della policy permette il confronto con una policy conservata, ma non il suo recupero: per riprodurre una decisione si devono conservare separatamente e secondo autorizzazione la policy e i dati strutturati di partenza. Non sono firme, autenticazione utenti o prova della veridicità delle evidenze. Le policy sono fornite dal richiedente; il titolare umano deve approvarle prima dell'uso reale.

## Provenienza e collaudo

I sei file originali ricevuti dall'utente sono conservati **byte per byte** in legacy/pensai_0_1/; le loro impronte coincidono con quelle calcolate sul PC. Verificabili con `(cd legacy && sha256sum -c SHA256SUMS)`. Non sono importati dal percorso operativo. I file in pensai/ sono gli adattamenti integrati a partire dai sorgenti originali. RC1 resta disponibile separatamente nel precedente ZIP. Non è stata modificata nessuna installazione sul PC.

`bash collauda.sh` include:
- 18 casi comuni JSON su entrambi i percorsi matematici.
- 100 prove casuali riproducibili per invarianti numeriche e permutazioni.
- Test di ogni gate, fonti, astensione, parità, rischio, confidenza, priorità, soglia, assenza di esecuzione.
- Test audit per privacy, integrità, ancora esterna, errore di scrittura, 16 scritture concorrenti.
- Test CLI, HTTP e schemi.
- 90 test unittest superati in ambiente isolato; risultato preciso in COLLAUDO.txt.

La sintassi JavaScript è verificata con Node e l'HTML viene servito da HTTP. L'ambiente isolato non consentiva l'avvio del binario Chromium: non c'è ancora collaudo interattivo grafico end-to-end. Nessuna suite originale di Foundation 0.1 era allegata; sono stati scritti test indipendenti. Nessuna modifica alle implementazioni C/C++/PHP, né dichiarazione di equivalenza 0.2. L'analisi di sensibilità, identità firmate, valutatori multipli, scadenze operative, HMAC e ancoraggio automatico restano evoluzioni successive.

**Condizione di rilascio:** superare il collaudo sul PC e verificare manualmente l'interfaccia con l'esempio, una parità, un gate FAIL, una priorità CRITICAL e la verifica audit; nessuna decisione reale ad alto impatto prima della convalida della policy e delle attestazioni da parte umana.
