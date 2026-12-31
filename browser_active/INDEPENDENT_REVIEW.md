# Richiesta di audit indipendente — PENSAI Browser 1.0

**Stato: IN ATTESA DEL CONTATTO DEL REVISORE UMANO ESTERNO.** Il responsabile ha scelto questa modalità. Il team che implementa il codice non può attestare indipendenza. Nessun audit esterno, certificazione o approvazione finale viene dichiarato.

## Perimetro e invarianti
- Repository mogol55/pensai-mcda, ramo browser-external/1.0-beta4-rc4, commit esatto indicato nella richiesta GitHub.
- Motore autonomo engine.py SHA256 7344fa154534c4d6bcdd15544bfa8a1f6e3d0a713aba3d221230e9ccd94fc753; baseline Beta 3 8685ae4eba524029ff192fad59bf7c48fb7909c6; RC4 invariato.
- Ambiente Linux isolato, dati sintetici, account di prova autorizzati. Non eseguire test contro terzi o PC produttivo.
- Eseguire i test del progetto indipendentemente, riprodurre le prove TLS/JS/HTML/CSS/codec/HLS/DASH; verificare anche fallimenti e limiti.

## Indagine richiesta
1. Modellazione minacce e confini di fiducia: UI, renderer, DOM, rete, TLS/DNS pinning, sessioni, codec, filesystem e IPC.
2. Verifica input non fidato, SSRF, percorsi/redirect, header ambigui, MIME, SRI/CSP, cookie e perdite di credenziali, isolamento processi e resource exhaustion.
3. Verifica supply chain: inventario runtime effettivo, versioni e advisory distro, inclusi Python, Tcl/Tk, Pillow, Poppler, FFmpeg, Duktape, libseccomp, OpenSSL; considerare backport distro.
4. Test di compatibilità con standard web pertinenti, dichiarando subset vs implementazione completa; niente promesse di compatibilità universale senza evidenza.
5. Report: revisore e indipendenza dichiarati, commit, ambiente, data, strumenti, metodi, risultati riproducibili, severità, remediation e retest, limiti e verdict esplicito.

## Gate per la release definitiva
- Test obbligatori verdi sul commit esatto; motori congelati identici.
- Audit indipendente ricevuto e verificato dal responsabile umano; nessun rilievo critico/alto non risolto, rischi residuali esplicitamente accettati.
- Inventario e valutazione delle vulnerabilità aggiornata, politica di manutenzione e disclosure.
- Per un browser universale: conformità HTML/CSS/JS/DOM moderne, Web APIs, OAuth/OIDC/MFA/WebAuthn, streaming adattivo/live, isolamento complessivo e interoperabilità verificata.
- Fino a quel momento **solo beta documentale sperimentale**, niente dati sensibili o credenziali reali. Un gate non eseguito non è un gate superato.
