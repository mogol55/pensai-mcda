# PENSAI Browser 1.0 Beta 4 — candidato sperimentale

Ramo separato, non versione definitiva per siti sensibili. RC4 e il trasporto HTTPS autonomo restano byte-identici. Il browser è documentale, non Chromium, Gecko o WebKit; Duktape è principalmente ES5.1. JavaScript inline su consenso in worker seccomp senza file/rete, DOM limitato e non persistente, CSS parziale, Basic e POST/cookie esclusivamente su servizi dimostrativi autorizzati. Niente OAuth/MFA/SSO, JS moderno completo, script esterni non verificati, HTML/CSS standard completo o pieno isolamento del browser.

## Beta 4
- Raccolta DOM e parsing moduli POST in worker seccomp separato, con schema, origine e campi convalidati. Form nascosti, template e attributi duplicati rifiutati.
- Controllo Ubuntu OVAL ufficiale per Jammy/Noble: audit_dependencies.py, richiede curl e oscap, nessun aggiornamento automatico. Risultato distinto dalla CI funzionale e dall’audit umano.
- Revisore umano scelto; contatto e relazione indipendente ancora da acquisire.
- Renderer HTML/CSS dei documenti di rete in processo seccomp separato, protocollo JSON limitato, validazione strutturale e URL nel controller. Non equivale a sandbox integrale (rete, UI e IPC nativo hanno perimetri distinti).
- HLS master limitata e selezione deterministica della variante con banda dichiarata minore; nessuno switching adattivo.
- Revisione esterna richiesta: vedere INDEPENDENT_REVIEW.md. Stato definitivo NON autorizzato in assenza di report indipendente e chiusura dei rischi.
- DASH statico con un solo periodo, adattamento, rappresentazione, SegmentList esplicita, init e frammenti fMP4 same-host, chiaro, durata max 120 s. No SegmentTemplate, audio/video separati, DRM o profili live.
- JS classico esterno opzionale, same-host e SRI SHA256/384/512 verificato, senza moduli, async/defer o rete durante esecuzione.
- CSP o base non supportata: blocco conservativo di JS, CSS, immagini e form; nessuna interpretazione CSP completa.
- Audit interno: controlli di segnale/gruppi processi, output decoder delimitato, chiusura sessione non riattivabile e blocco preferiti con query. Vedi SECURITY_AUDIT.md.
- Credenziali Basic legate all’URL esatto della challenge, non reinviate ad altri URL o POST; cookie di sessione separati.
- Landlock ABI >= 3, no_new_privs e seccomp per i processi nativi PDF, immagini e player. Accesso in lettura al runtime di sistema, scrittura solo nell'area temporanea privata del decoder; niente home, rete IP o accesso generico ai file personali. Il player mantiene accesso intenzionale a credenziali Xauthority e IPC Unix per audio/display: X11 e servizi desktop restano una superficie di fiducia; non equivale a una sandbox completa del browser. Il worker fallisce se l'isolamento non si attiva. Le credenziali non vengono passate ai decoder.
- HLS VOD in chiaro, playlist media .m3u8 finita, segmenti MPEG-TS stesso host via HTTPS con DNS pinning e TLS verificato; max 60 segmenti, 128 MiB / 120 s, max 8 MiB per segmento. Niente playlist master arbitraria, live, DRM, chiavi, range, redirect o streaming adattivo. Il player riceve byte su pipe e mai un URL.
- CSS: priorità !important, colori esadecimali brevi e selettori attributo con valori semplici tra virgolette; resta un sottoinsieme del layout CSS.
- DOM: classList, selettori composti, firstChild/lastChild, remove, contains, hasAttribute. Nessuna API di rete o storage JS.
- Installazione privata separata, no sudo, preflight JavaScript e probe Landlock/seccomp; mai sostituire versioni precedenti.

## Collaudo/avvio (Linux)
Richiede Python 3.11+, Tk, Pillow, Poppler, FFplay, FFmpeg per test, OpenSSL, libduktape.so.207, libseccomp.so.2 e Landlock ABI 3+. 
    python3 -m unittest discover -s browser_active -p 'test_*.py' -v
    python3 browser_active/browser.py --ui-smoke
    python3 browser_active/media_smoke.py
    python3 browser_active/transport_smoke.py
    python3 browser_active/install.py
    python3 "$HOME/.local/share/pensai-browser-1.0-beta4/1.0.0b4/browser.py"

In caso di errore o test nativi saltati non installare; il runner deve supportare Landlock. Prima di dichiarare una release definitiva sono necessari collaudi reali del desktop, audit indipendente, conformità Web Platform Tests e strategia di manutenzione delle dipendenze. Non usare dati sensibili o credenziali reali.
