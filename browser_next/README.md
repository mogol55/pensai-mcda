# PENSAI Browser 1.0 Alpha 1 — milestone documentale

**Pre-release sperimentale, NON browser 1.0 definitivo.** Si affianca alle installazioni precedenti e lascia immutati PENSAI Unificato 1.0, Navigator Daily, prototipo 0.1 e RC4. Il file engine.py è una copia byte-identica al motore autonomo già collaudato. Nuovo livello risorse usa le stesse funzioni di indirizzamento, DNS pubblico, connessione TCP vincolata all'IP e TLS; nessun Chromium, WebKit o browser incorporato. Pillow, Poppler e FFplay sono librerie/strumenti separati di decodifica, non motori di navigazione.

## Funzioni

- Schede, barra URL/ricerca, home, preferiti, cronologia in RAM, ricerca nella pagina, zoom e informazioni sulla fonte.
- HTML statico e CSS parziale: regole interne e fogli esterni solo su richiesta, sullo stesso host (max 4, 512 KiB complessivi). Selettori tag/id/classe, combinazioni, discendenti e figli, peso, corsivo, dimensione, allineamento e colori. Non applica layout flex/grid, posizionamento, media query, font remoti, immagini CSS, pseudoclassi, animazioni o @import. La resa non è equivalente a un browser standard.
- PNG, JPEG, GIF (primo fotogramma), WebP, BMP, caricati solo su richiesta, stesso host per risorse secondarie. Max 4 MiB e 8 milioni di pixel, output RGB max 900×900. Pillow in subprocess limitato; niente SVG attivo.
- PDF: testo dalle prime 30 pagine e visualizzazione raster su richiesta di una pagina 1–300 (Poppler, max 8 MiB). Nessun JavaScript o azione PDF eseguita; niente compilazione di PDF.
- Moduli HTML GET same-host con campi search/text/number semplici, valori inseriti esplicitamente e URL confermato. Niente campi password, hidden, login, POST, cookie, upload, form complessi, né invio automatico.
- Download volontario (max 16 MiB), tipo ammesso, destinazione scelta dall'utente, esclusiva, modalità 0600 dove supportata. Nessuna apertura automatica. SHA-256 del file salvato, non prova di attendibilità.
- Media diretti entro 16 MiB (MP4, WebM, Ogg, WAV, MP3 compatibili): prima acquisiti dal motore, poi riprodotti su richiesta con FFplay locale separato, input pipe, demuxer vincolato, protocollo pipe-only, limite 120 s. Non funziona con tutti i container/codec, filmati che richiedono seek, streaming adattivo, DRM o YouTube. Non esegue playlist o URL nel player.
- Trasferimento HTTPS con gzip limitato, certificato/hostname verificati, blocco rete privata e DNS misto; nessun proxy, cookie, rete locale o HTTP. Redirect a nuovo host richiedono conferma per pagine, risorse secondarie solo stesso host. SHA-256 sulla rappresentazione dopo eventuale decompressione, non sui byte di framing di rete. Fonti e fingerprint non provano verità, indipendenza, firma o catena di custodia.

## Avvio

Python 3.11+ con Tk, Pillow; Poppler (pdftotext/pdftoppm) per PDF e FFplay per media. Linux. Nessun servizio, porta locale, aggiornamento del sistema, modifica al browser di default o al motore RC4. Directory privata separata: ~/.local/share/pensai-browser-1.0-lab. Preferiti salvati solo su richiesta, cronologia per scheda solo RAM.

```sh
python3 -m unittest discover -s browser_next -p 'test_*.py' -v
python3 browser_next/install.py  # no sudo
python3 "$HOME/.local/share/pensai-browser-1.0-lab/1.0.0a1/browser.py"
```

## Gate ancora aperti per 1.0 definitivo

DOM/HTML5 standard; CSS layout e compatibilità; JavaScript/ECMAScript isolato con DOM e API web; cookie e storage per origine, sessioni e autenticazione/POST; CORS/CSP e modello di navigazione; sicurezza dei download, sandbox multiprocesso e audit indipendente; protocolli e media streaming; accessibilità, compatibilità, aggiornamenti e regression suite web-platform-tests. I decoder hanno limiti di processo ma non una sandbox OS completa; il player necessita di accesso a display/audio. Non è un sistema antiphishing e non va usato per servizi sensibili, bancari, account o dati personali. Non è una certificazione. La scelta di mantenere il motore autonomo implica lavoro ulteriore sostanziale, non la sostituzione con una WebView commerciale.
