# PENSAI NAVIGATOR 1.0 — laboratorio autonomo

Motore documentale indipendente da browser, basato solo su Python 3.10+ standard library e SQLite. Baseline Governance `559b0421c5bb6520ec3445aef6857edf4857f13e`; RC4 congelato `b0a36cf064c6aa9053db14c8f15e8e5838156aaa`. Nessun merge, installazione, servizio autonomo in background o nuova autorità decisionale. TRA resta su un altro ramo.

## Funzioni e limiti

- HTTPS GET con verifica certificato e hostname, SNI, socket IPv4 pubblico vincolato al risultato DNS: niente proxy, cookie, login, POST, JavaScript, rendering, browser/WebDriver, LLM o servizio esterno di ricerca.
- Allowlist esplicita di massimo 8 host esatti, HTTPS 443, URL semplici ASCII senza query, frammenti, credenziali, indirizzi IP, encoding percentuale o percorsi ambigui. Ogni redirect (max 3) e link viene ricontrollato, anche rispetto ai robots. Nessun accesso a IP privati, locali, multicast o riservati; IPv6-only non supportato. Non è un firewall del sistema: per uso non sperimentale aggiungere egress firewall/sandbox dedicata, policy DNS e verifiche avversarie indipendenti.
- Robots gestiti in modo restrittivo: 404 = nessuna direttiva riscontrata, 200 solo text/plain UTF-8, gli altri stati (compresi redirect, rate limit ed errori) bloccano. Tutti i prefissi Disallow da tutti i gruppi sono rispettati, anche se un Allow li derogherebbe; wildcard, anchor, encoding e request-rate non supportati bloccano, così come ritardi oltre 5s. Ritmo minimo 1 secondo per host nel singolo processo. Nessuna pretesa di implementazione completa RFC 9309; non eseguire processi paralleli sullo stesso host.
- Limiti: 8 seed, profondità 0–2, massimo 12 tentativi pagina e 36 richieste totali; singola richiesta in subprocess con timeout totale 15 secondi; 512 KiB per pagina, 128 KiB per robots, massimo 40 link e 4.000 termini distinti per pagina. Solo HTML e testo, charset selezionati; niente PDF, file binari, archivi, compressione. Filtri conservativi di X-Robots-Tag e meta robots; blocco se restrizioni non comprese; rel nofollow non seguito. Non aggirare restrizioni o paywall.
- Estrae testo statico ignorando script, form e altri elementi attivi; non garantisce corrispondenza al testo visualmente visibile. Non esegue né interpreta le istruzioni della pagina. L'indice privato SQLite nuovo contiene titoli brevi, URL, orari UTC, redirect, hash SHA-256 dei byte, tipo e dimensione, termini normalizzati e frequenze. Nessuna copia integrale del documento, nessun invio al motore decisionale. I termini/titoli/URL possono comunque contenere dati personali o materiale soggetto a diritti: usare soltanto fonti pubbliche autorizzate, evitare dati personali, valutare privacy e licenze, non pubblicare l'indice. Hash del corpo non ricostruibile dall'indice privo del corpo.
- Ricerca indipendente e deterministica: AND dei termini (fino a 12), ordinamento per frequenza e URL, limite 8 risultati; nessuna ricerca dell'intero web, modello semantico, traduzione o ranking di verità. Occorre partire da URL noti. Fonti host-distinte o hash-distinte possono essere derivate dalla stessa origine: l'indipendenza resta NOT_ESTABLISHED. Nessuna verifica fattuale automatica. Zero risultati significa NON_SO nell'indice, non assenza sul web.
- Verifica locale: integrità SQLite, digest di metadati/termini, limite e schema previsto, opzionale digest del file atteso conservato in sede fidata. Hash non autentica soggetti, non prova verità o l'acquisizione storica. Recheck riacquisisce esplicitamente la fonte secondo policy e confronta i byte, senza sovrascrivere l'indice o dichiarare vera la fonte.
- Overlay Studio: importa dossier JSON locale strettamente strutturato, selezione umana, URL mostrati solo come testo, nessun fetch, nessun testo originale o modifica al caso, gate, audit o punteggi. Dossier dichiarato, non firmato, non autentica il TLS storico. Il browser non serve al motore di navigazione; è solo l'interfaccia di Studio.

## Uso locale (in una cartella privata, dopo le verifiche)

Esempio su dominio pubblico di prova: solo con connessione autorizzata, verificare condizioni d'uso e policy prima di acquisire. I risultati dipendono dalla disponibilità web.

```sh
python3 navigator/navigator.py crawl --allow-host example.org --seed https://example.org/ --depth 0 --limit 1 --out "$HOME/pensai-nav.sqlite3"
python3 navigator/navigator.py verify --index "$HOME/pensai-nav.sqlite3"
python3 navigator/navigator.py search --index "$HOME/pensai-nav.sqlite3" --query example --out "$HOME/pensai-nav-dossier.json"
python3 navigator/navigator.py recheck --index "$HOME/pensai-nav.sqlite3" --allow-host example.org --url https://example.org/
```

Conservare il digest stampato da crawl in sede fidata; passarne il valore con --expected-sha256 a verify/search/recheck. Senza ancora si verifica l'integrità interna, non la provenienza. Nuovi file privati mode 0600, nessuna sovrascrittura. Non riutilizzare indici con writer concorrenti, file non fidati o host compromesso. Se la fonte non è accessibile o non produce testo indicizzabile il pilot si astiene o restituisce zero risultati; non aggirare protezioni.

## Collaudi

```sh
python -m unittest discover -s navigator -p test_navigator.py -v
node --test navigator/test_model.cjs
python navigator/smoke.py  # prova reale opzionale, example.org/example.com
```

La pipeline ha un job ermetico (regressioni RC4 e tutti gli overlay, mock DNS/trasporto, dossier, prova browser con payload RC4 byte-identico) e un job HTTPS reale separato su domini pubblici di esempio. Il job reale può fallire per rete, robots o contenuti esterni e non è sostituito da risultati simulati. Il pacchetto contiene solo codice, UI e documentazione; nessuna fonte acquisita né indice.
