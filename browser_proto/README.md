# PENSAI Browser 0.1 — prototipo desktop

Interfaccia nativa Tk distinta dai browser commerciali, con schede indipendenti, barra URL/ricerca, indietro/avanti, aggiornamento, home, preferiti persistenti privati, cronologia in memoria per scheda, ricerca nel documento, collegamenti cliccabili (Ctrl+clic apre nuova scheda), informazioni sulla fonte e scorciatoie da tastiera. Il motore HTTPS è il file Navigator Daily 1.1 invariato (confrontato in CI). Nessun Chromium, Firefox, WebKit o browser incorporato.

## Avvio

Python 3.11+ con Tk, Linux, senza dipendenze Python aggiuntive.

```sh
python3 browser_proto/browser.py
# installazione separata nel menu applicazioni (senza sudo)
python3 browser_proto/install.py
```

Digitare un dominio HTTPS o un termine di ricerca; confermare il provider della query (Wikipedia IT/EN, Crossref, istanza SearXNG autorizzata con API JSON). Il provider riceve la query e l'IP. Non inserire dati personali, credenziali o token. La ricerca non copre autonomamente tutto il web.

Il renderer HTML nativo converte titoli, paragrafi, link, liste, citazioni, codice e subset di stili inline (peso, corsivo, colore leggibile). Le tabelle sono testuali. I contenuti attivi e i form non vengono eseguiti. Le immagini non sono caricate automaticamente: cliccare il segnaposto per richiedere un PNG sullo stesso dominio. PNG limitato a 1 MiB, 800×800, 8 bit RGB/RGBA/grigio, non interlacciato; conversione in PPM a byte limitati, senza decoder PNG nativo. JPEG, GIF, SVG, WebP e immagini cross-domain non supportate. Nessun caricamento di stylesheet esterni, nessuno script, CSS layout completo, HTML5 completo, cookie, login, POST, download generici, video, PDF, WebSocket, estensioni, reti private o HTTP. Non è compatibile con molti siti moderni; **non usarlo come sostituto universale o per servizi sensibili**.

## Sicurezza e privacy

TLS con verifica hostname e socket vincolato a IP pubblico risolto; DNS misto, IP privati e URL non HTTPS bloccati. Cambi di dominio via redirect richiedono conferma. Richieste con timeout, dimensioni limitate e nessun caricamento automatico di risorse. Il renderer non è una sandbox di sistema; non è un prodotto certificato. I preferiti sono salvati solo su richiesta in ~/.local/share/pensai-browser-prototype/bookmarks.json, con directory 0700 e file 0600; la cronologia per scheda resta in RAM (max 10 schede, 14 voci per scheda). Nessuna telemetria, nessuna porta aperta, nessun invio al motore RC4. I fingerprint delle fonti non attestano verità, reputazione o indipendenza. Nessun crawler automatico; lettura e ricerca umane esplicite.

La versione frozen PENSAI Unificato 1.0 e Navigator Daily restano invariati. Il prototipo usa un percorso e un collegamento desktop separati, non sostituisce il browser predefinito.

## Test

```sh
python3 -m unittest discover -s browser_proto -p 'test_*.py' -v
xvfb-run -a python3 browser_proto/browser.py --ui-smoke
python3 browser_proto/smoke.py
```
