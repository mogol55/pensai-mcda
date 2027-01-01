=== PENSAI Site Guardian ===
Contributors: pensai
Tags: links, 404, governance, decision support
Requires at least: 6.2
Requires PHP: 7.4
Stable tag: 3.1.0
License: GPL-2.0-or-later

Adattatore WordPress per il portale pensai.eu e PENSAI MCDA RC4, con Site Freeze antiregressione.
Un solo motore decisionale, controllo umano e diagnosi conservativa.

== Installazione ==
1. Effettuare un backup completo di WordPress (file e database). Se disponibile, collaudare prima in staging con il dominio previsto.
2. Plugin > Aggiungi nuovo > Carica plugin. Caricare il file ZIP senza estrarlo. Se è già installato PENSAI Site Guardian 3.0.0, 2.0.0 (o Link Guard 1.0.0), scegliere Sostituisci la versione corrente con quella caricata: cartella pensai-link-guard e file principale sono identici. Le opzioni di registro 2.0 e delle baseline 3.0 restano invariate. Non disinstallare prima il plugin. Altrimenti installare e attivare.
3. Svuotare l'eventuale cache delle pagine. Verificare il sito in una finestra privata.
4. Strumenti > PENSAI Site Guardian > 0. Antiregressione — PENSAI Site Freeze.

== Protezione dei collegamenti ==
* Mantiene Link Guard 1.0.0: corregge in fase di visualizzazione i 12 URL storici ?page_id=1001, 1002, 1004–1009, 1011–1014, usando le pagine pubblicate già esistenti.
* Redirect temporaneo HTTP 302 per GET/HEAD a questi soli indirizzi, soltanto su un vero 404 con destinazione pubblicata, non protetta e locale. Un ID tornato valido non viene sostituito.
* Nasconde nel menu il solo riferimento Pubblicazioni 207 se l'ID non identifica una pagina pubblicata. Nessun redirect alla homepage per quell'ID o per errori sconosciuti.
* Nessun cambiamento ai menu salvati, ai contenuti, ai permalink o al tema. L'editor Aspetto > Menu può continuare a mostrare i vecchi URL. Ambito limitato a pensai.eu e www.pensai.eu.

== Procedura decisionale ==
1. Strumenti > PENSAI Site Guardian: il controllo locale elenca pagine pubblicate, riferimenti storici, possibili duplicazioni, richieste da verificare manualmente e link CPU nel contenuto HTML editoriale di Demo. Non effettua richieste HTTP, non certifica disponibilità pubblica, cache o servizi esterni; non è uno scanner universale. Il limite è 500 voci del menu principale.
2. Scegliere scadenza, priorità e un'eventuale nuova alternativa; esportare il caso JSON. I pesi iniziali riprendono la policy del precedente collaudo PENSAI.EU (impatto .30, convenienza .15, rapidità .15, sicurezza .20, etica .20; soglia .65). Valutazioni, rischio, confidenza, gate e attestazioni sono ignoti all'esportazione; il plugin non inventa evidenze.
3. Completare il caso con l'effettivo motore originale PENSAI MCDA RC4. Mantenere invariati titolo, obiettivo, scadenza, priorità, ID/nomi delle alternative e policy. Non inserire dati personali, credenziali o contenuti riservati. Se ci si avvale di un assistente, fornire il JSON e le evidenze reali e verificabili.
   Versione congelata: https://github.com/mogol55/pensai-mcda/tree/b0a36cf064c6aa9053db14c8f15e8e5838156aaa/operational
   Usare il suo ambiente CPU, Python e binario Rust ufficiale (compilato e verificato come indicato nel relativo README), non la demo Hugging Face semplificata.
   Dalla cartella operational, esempio con percorsi assoluti propri:
   PENSAI_REQUIRE_RUST=1 PENSAI_RUST_BIN=/percorso/pensai-mcda python3 -m pensai --audit /percorso/audit.sqlite3 decide /percorso/caso.json > /percorso/record.json
   python3 -m pensai --audit /percorso/audit.sqlite3 audit-verify --expected-head IMPRONTA_HEAD_DEL_RECORD
   Conservare la bozza, il caso completato, il Decision Record e l'audit; verificare la provenienza e la catena prima dell'importazione.
4. Selezionare in WordPress lo stesso caso, confermare la provenienza e importare il record originale (max 1 MB). Controlli di forma, correlazione, release RC4, impronte della policy congelata, MATCHED dichiarato e nessuna autorizzazione automatica. Non si verifica crittograficamente l'origine del file e non si ricalcolano punteggi. Il plugin archivia esclusivamente riepiloghi e impronte del record.
5. Registrare revisione umana: approva per intervento separato, sospendi o rifiuta. Una astensione non può essere approvata. Il plugin non esegue l'intervento: procedere separatamente dopo backup e revisione.
6. Registrare post-check dopo collaudo pubblico manuale; il confronto numerico nel plugin deriva esclusivamente dal database locale.

== Registro e ripristino ==
Il registro è riservato agli amministratori, con controlli di capability e nonce. Vengono conservati al massimo 20 casi e 20 revisioni e post-check per caso, senza cancellazione automatica. Esportare e conservare il registro prima di svuotarlo esplicitamente; il registro non sostituisce i Decision Record né l'audit RC4. I file importati non sono pubblicati nel sito o caricati nella Libreria Media.
La disattivazione del plugin disattiva la protezione Link Guard. Nessun contenuto è riscritto. Per annullare eventuali interventi manuali utilizzare le revisioni e i backup WordPress. Non è previsto un rollback automatico. Il registro può essere esportato o eliminato separatamente nella schermata amministrativa.
 
== Collaudo ==
Test della bozza e di un caso sintetico con il motore originale RC4 Python/Rust in CPU: ASTENSIONE con evidenze mancanti, RACCOMANDAZIONE in prova sintetica; MATCHED e catene audit valide, execution_authorized=false. Sono prove del contratto, non decisioni reali sul sito. Controlli statici e integrità del pacchetto ZIP; runtime PHP e istanza WordPress non disponibili nell'ambiente di preparazione, quindi attivazione, interfaccia e import/export effettivi richiedono collaudo WordPress. 

== Site Freeze 3.0: procedura antiregressione ==
1. Prima di congelare: completa la pagina Progetti (/progetti-2/) con il collegamento effettivo a PENSAI Browser. Rimuovi dalla pagina Browser il blocco duplicato che rimanda alla stessa pagina. Verifica nella navigazione pubblica il sottomenu Progetti, la pagina Browser, Demo, le destinazioni GitHub e le pagine chiave; fai un backup COMPLETO di file e database dell’hosting e conserva una copia privata recuperabile. La schermata mostra i controlli locali mancanti; non si congela uno stato incompleto o con requisiti locali mancanti.
2. Nella sezione 0, controlla il digest corrente e spunta le dichiarazioni veritiere di backup, collaudo pubblico e riesame del rischio residuo. Premi Congela stato di riferimento. Se l’inventario è cambiato dal momento della schermata, l’acquisizione viene rifiutata. L’acquisizione non è una transazione globale del database: non apportare modifiche contemporaneamente.
3. Esporta riferimento e confronto JSON. Conserva privatamente il file insieme al backup, alle esportazioni WordPress XML (complementari, non complete) e agli audit RC4 originali. Il JSON contiene soltanto metadati, percorsi pubblici, struttura del menu, inventario software, contatori e impronte; non contiene i testi delle pagine, i valori delle query URL, configurazioni segrete né credenziali. È comunque un documento amministrativo: non pubblicarlo integralmente su GitHub.
4. In caso di modifica, apri la sezione 0 o Verifica ora. COINCIDE LOCALMENTE significa solo uguaglianza delle impronte nel perimetro descritto. INCOMPLETO o REQUISITI DA VERIFICARE sospendono il congelamento; VARIAZIONI DA RIESAMINARE segnala aggiunte, rimozioni o modifiche, non necessariamente difetti. L’esportazione include il delta completo. Nessuna attività pianificata o richiesta HTTP: la verifica è manuale e locale.
5. Per promuovere uno stato cambiato, esporta un caso RC4 antiregressione. I contatori e la relazione con l’impronta precedente e attuale vengono inseriti come informazioni dichiarate, mai come punteggi, attestazioni o stime. Usa il motore originale RC4; verifica l’audit fuori da WordPress e importa il Decision Record nativo con il flusso già disponibile. Il caso deve riferirsi al riferimento attivo. L’astensione e il rischio residuo nullo/ignoto non sono approvabili per questi nuovi casi. Il vincolo di accettazione umana non modifica il contratto RC4 né i record precedenti. RC5 resta candidato non attivato. Non è richiesta o generata una stima fittizia.
6. Dopo l’intervento manuale autorizzato separatamente, verifica il sito pubblico e registra il post-check RISOLTO DICHIARATO dopo la revisione umana APPROVATO DA UMANO. Il post-check deve contenere il digest locale identico a quello corrente e tutti i controlli obbligatori soddisfatti. Soltanto allora si può promuovere il nuovo stato (con le tre dichiarazioni), senza sovrascrivere quello precedente. Riprova review/post-check se l’impronta cambia. Il plugin non attribuisce automaticamente una decisione, non ripristina e non fa modifiche al sito.
7. Fino a 8 riferimenti, inclusa la baseline attiva. Esporta prima di archiviare definitivamente un riferimento storico; il riferimento attivo non è eliminabile. Il registro 2.0 resta separato; la sua cancellazione esplicita non cancella le baseline, ma può perdere le evidenze necessarie alla promozione. Non cancellare senza conservare registro e JSON originali. Il blocco di scrittura impedisce aggiornamenti concorrenti; se un arresto anomalo lascia il registro occupato, non eliminare la baseline. Chiedere assistenza per verificare e liberare esclusivamente il lock dedicato a processo terminato.

== Perimetro e limiti ==
* Pagine e articoli pubblicati non protetti (max 300, 500 KB per contenuto, 8 MB complessivi), hash di titolo/contenuto/estratto/template e href, identità, slug, percorso e struttura. I blocchi dinamici e shortcode non sono renderizzati. Non si catturano media, utenti, dati riservati, bozze, custom post type, widget, opzioni arbitrarie o database completo.
* Menu principale assegnato (max 500 voci), ordine, padre, URL tramite impronte, trasformazione Link Guard e destinazioni locali; posizione dei menu. Il menu figlio è incluso anche se non visibile a riposo. Non si certificano comportamento hover, accessibilità mobile, cache o risposta HTTP. I vecchi riferimenti protetti restano. Diagnosi dei link locali, incluse ancore e archivi non risolti da verificare manualmente; 3000 href, 400 locali distinti risolti. La classificazione locale non verifica esternamente un 404 o un servizio terzo.
* Inventario di versioni plugin installati/attivi, mu-plugin/drop-in, temi installati, WP, PHP, tema attivo/genitore e impostazioni selezionate. Impronte dei file testuali PHP/CSS/JS/JSON/HTML del tema attivo e genitore e dei sei file Guardian (compreso il modulo e il manifesto Ecosystem Registry). Non si verifica il codice di tutti i plugin, i binari, upload, patch di sistema o vulnerabilità delle dipendenze. Limiti per cartella tema: 2000 elementi, 500 file, 20 MB, 4 MB/file; link simbolici non seguiti. Oltre 300 componenti plugin, 100 temi o 500 KB di stato non si congela.
* Controlli di riferimento specifici del portale: pagine chiave, menu Browser anche figlio, link Browser in Progetti, assenza auto-link Browser, riferimenti pubblicati Browser e CPU, oggetti locali mancanti noti. Le destinazioni GitHub fissate sono quelle della Beta 3 auditata e dell’attuale Demo. Per una versione futura dei progetti, riesaminare e aggiornare esplicitamente le destinazioni previste; non aggirare i controlli. I link esterni non sono interrogati.
* Hash SHA-256 per rilevare modifiche accidentali, non firme o attestazioni di provenienza; amministratore/database compromessi possono alterare dati e hash. Esportare e conservare fuori dal sito. Accesso amministrativo, capability, POST e nonce; nessuna chiamata a GitHub, Hugging Face o MCDA dal plugin. Nessuna modifica dell’engine originale e nessuna autorizzazione automatica. Antiregressione significa rilevare e riesaminare il cambiamento, non bloccare gli aggiornamenti di sicurezza.
* Nessun ripristino automatico. Il backup dell’hosting/ripristino su staging resta indispensabile. Disattivando il plugin si disattiva anche Link Guard; non si alterano contenuti o permalink.

== Collaudo 3.0 / staging ==
Prima dell’installazione di produzione, in una copia staging con dominio pensai.eu in ambiente isolato e senza credenziali reali:
- Verificare sintassi PHP 7.4+ (php -l sui tre file PHP) e attivazione WordPress 6.2+, schermata Strumenti senza warning, registro 2.0 presente.
- Controllare diagnosi e vecchi redirect/sottomenu, esportazione JSON e controlli locali Browser/Progetti/CPU. Il riferimento deve essere assente fino alla conferma umana; un controllo mancante, inventario troncato o digest cambiato deve impedire il congelamento.
- Dopo backup e test pubblico dichiarati, congelare solo su staging; verificare che una seconda scansione invariata coincida. Cambiare un testo di prova, posizione/gerarchia menu e una versione di prova; il confronto deve segnalare rispettivamente documents/menu/plugins (o themes/settings). Ripristinare il testo; verificare l’impronta coincidente quando tutte le modifiche sono annullate. Non cambiare file o plugin in produzione per fare prove.
- Provare utente senza manage_options e POST senza nonce: rifiuto. Un caso RC4 con astensione non può essere approvato; un caso antiregressione con rischio zero/ignoto non può essere approvato. Verificare promozione solo dopo caso RC4 reale, revisione e post-check del digest corretto. Esportare e archiviare un riferimento storico, rifiuto per attivo. Ripristinare v2 dal backup in caso di anomalie.
- Test eseguiti durante preparazione: controlli statici e integrità del ZIP; fixture sintetica rappresentativa del contratto 3.0 sottoposta al motore originale RC4 CPU, Rust MATCHED, ASTENSIONE con valori ignoti, catena audit valida, execution_authorized=false. La fixture non è stata prodotta eseguendo PHP. PHP CLI e WordPress non disponibili nell’ambiente di preparazione: collaudo runtime, UI e installazione in staging ancora da effettuare.

== Ecosystem Registry 1.0 (Site Guardian 3.1.0) ==
Registro documentale dei commit pubblici PENSAI osservati su GitHub e degli stati dichiarati, con perimetro e limiti. I dati non sono un Decision Record o una prova di sicurezza. La data è quella dell’osservazione, non un aggiornamento in tempo reale; i gate aperti/bloccati o non attestati non vengono promossi. Nessun contenuto storico riservato, corpus o dato amministrativo viene incluso.
* Strumenti > PENSAI Ecosystem Registry, oppure il pulsante nel pannello Site Guardian. Nessuna scrittura nel database, pagina, menu, cron, REST endpoint o richiesta automatica a GitHub.
* Il modulo legge un manifesto JSON a dimensione limitata, controlla SHA-256 e formato; i link sono costruiti esclusivamente su github.com/mogol55/pensai-mcda e i testi sono escapati. L’impronta identifica la copia, non autentica la fonte né valida i gate. Registro non disponibile e acquisizione incompleta se il file non è verificabile.
* Il riferimento 3.0 originale rimane attivo e storico; l’installazione di 3.1 modifica intenzionalmente versione e impronte Guardian. Non creare una nuova baseline o modificare la precedente. Conservare il backup, esportare il confronto, valutare e registrare la modifica tramite RC4 originale, riesame umano e post-check prima di promuovere.
* Lo shortcode [pensai_ecosystem_registry] rende la stessa fotografia pubblica solo su pensai.eu e solo inserendolo manualmente in una pagina; nessuna pagina viene creata/aggiornata automaticamente. Non inserirlo prima della revisione. Aggiungere una pagina o uno shortcode modifica documents e (se inserita una voce) menu; il Site Freeze registrerà tali scostamenti. La scansione non espande shortcode: verificare manualmente il rendering e i collegamenti.
* Aggiornamento futuro: acquisire nuovi riferimenti pubblici, rivedere il manifesto, la data, i limiti e l’impronta in una nuova versione del plugin con test su ramo distinto; non scaricare aggiornamenti automatici. Non sostituire baseline, non usare token, non pubblicare l’esportazione amministrativa. Il ritorno al pacchetto 3.0.0 esatto ripristina i file precedenti, ma non annulla modifiche indipendenti al sito: ricontrollare il confronto.
* Il motore RC4 e il suo template JSON restano identici; le schede non introducono scoring o valutazione normativa.

== Changelog ==
= 3.1.0 =
* Ecosystem Registry 1.0 in sola lettura, manifesto pubblico con impronta e validazione, shortcode ad attivazione editoriale esplicita, inclusione dei due file nel Site Freeze senza cambiare schema, storico o criteri di promozione.

= 3.0.0 =
* Site Freeze: impronte locali, storico, delta, requisiti Browser/Progetti/CPU, esportazione JSON, promozione governata tramite il flusso RC4 originale. Nessun motore aggiunto.
= 2.0.0 =
* Diagnostica locale, scambio JSON nativo con RC4, registro, revisione umana e post-check. Link Guard 1.0.0 conservato.
