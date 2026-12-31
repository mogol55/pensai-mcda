# PENSAI Navigator 1.1 — Daily

Applicazione desktop Linux indipendente, per navigazione documentale quotidiana e ricerca esplicita. Non usa Chromium, Firefox, WebKit, WebDriver, browser incorporati o LLM. Non modifica PENSAI Unificato 1.0 (commit congelato `1138da465fb372f96c5ccef2e29704394762f4e0`) né RC4, non apre porte, non avvia servizi, non si registra come browser predefinito.

## Uso

Python 3.11+ con Tk, connessione HTTPS e certificati CA funzionanti. Nessuna dipendenza Python esterna.

```sh
python3 navigator_daily/app.py
# opzionale: launcher nel menu desktop; nessun sudo
python3 navigator_daily/install.py
```

- Barra URL: inserire dominio o indirizzo HTTPS, anche con query e caratteri Unicode; non digitare password/token. Lettura di HTML/XHTML e testo statico, collegamenti selezionabili, indietro/avanti, ricarica. Il passaggio a un diverso dominio via redirect richiede conferma.
- Ricerca: Wikipedia IT/EN via MediaWiki, Crossref per letteratura scientifica, SearXNG opzionale (specificare un'istanza propria o autorizzata con API JSON abilitata), oppure pagine visitate in memoria. I servizi esterni ricevono la query e l'IP: niente dati riservati. Wikipedia e Crossref non coprono l'intero web; SearXNG usa i propri fornitori. Non fa scraping delle SERP non autorizzato; non aggira CAPTCHA, paywall o restrizioni.
- Segnalibri di sessione: import/export JSON volontari, file nuovo 0600; non viene salvata automaticamente la cronologia. Per lavori sensibili usare un filesystem privato: un filesystem senza permessi Unix appropriati non garantisce riservatezza.
- Fonti: URL, titolo, tipo, data UTC di ricezione, byte e SHA-256, redirect e direttive dichiarate. Ricaricando una fonte già visitata confronta i byte, mantenendo soltanto l'ultima acquisizione per URL in sessione. L'esportazione contiene metadati, non il testo. Non costituisce prova di integrità storica, verità, autorevolezza, indipendenza, firma o catena di custodia. Il formato Daily è deliberatamente diverso dal dossier Studio 1.0, non viene importato in RC4 e non autorizza decisioni.

## Sicurezza e limiti

È un lettore, non un browser HTML/CSS/JavaScript completo. Nessun login, cookie, upload, download binario, PDF, immagini, video, form, JavaScript o rendering CSS, non apre siti HTTP, porte non standard, IP letterali, rete locale, proxy o URL con credenziali. Il parser mostra testo statico, non garantisce corrispondenza visiva. Non è compatibile con siti che richiedono JavaScript, autenticazione, compressione non negoziabile o documenti oltre 2 MiB. Non offre navigazione anonima: i siti vedono l'IP. Non è destinato a operazioni bancarie, amministrative o sensibili. Nessun crawl automatico: ogni apertura è una richiesta di lettura umana esplicita, senza risorse secondarie; nessun indice globale, nessuna persistenza automatica di pagine. Le API usate devono essere consentite dai rispettivi termini. Direttive meta/X-Robots-Tag sono mostrate come metadati; non si tratta di un crawler che implementa robots.txt. Il laboratorio 1.0 con crawler restrittivo rimane separato e invariato.

Il motore richiede TLS con hostname verificato, risolve solo indirizzi pubblici e vincola il socket all'IP verificato evitando seconde risoluzioni/proxy. Blocca risultati DNS misti pubblici/privati, indirizzi riservati e transizioni IPv6 note. Ogni richiesta vive in un subprocess con limite 18s, massimo 3 redirect sullo stesso host (cambio host solo con conferma), limite corpo 2 MiB, nessuna risorsa attiva, nessuna richiesta parallela nel singolo processo. Non è un firewall di sistema. Per ambienti ad alta sicurezza occorrono sandbox/egress firewall e audit indipendente. La reputazione del dominio non è verificata; non ci sono Safe Browsing, protezione antiphishing certificata o gestione password. Non impostare come browser principale.

## Collaudi

```sh
python3 -m unittest discover -s navigator_daily -p 'test_*.py' -v
python3 navigator_daily/app.py --ui-smoke # richiede schermo oppure xvfb-run
python3 navigator_daily/smoke.py
python3 navigator_daily/smoke.py --provider 'Wikipedia IT'
python3 navigator_daily/smoke.py --provider Crossref
```

Le prove reali dipendono da disponibilità e policy delle fonti. I test simulati non attestano un collegamento reale. Questa versione affianca il pilot congelato: non è una certificazione e non sostituisce un browser grafico generico.
