# PENSAI Browser 1.0 Beta 2 — revisione interna di sicurezza

Data: 2026-12-31. Perimetro: browser_active derivato dal commit Beta 1 9e3051362627dcfa26b03d7e7146f1c776155acf. RC4, Navigator e motore HTTPS preservati. Revisione manuale dei confini e test di regressione; NON audit indipendente, fuzzing esaustivo, certificazione o attestazione di sicurezza.

| Rilievo | Rischio | Correzione | Verifica prevista |
|---|---|---|---|
| CSP ignorata nei caricamenti CSS/immagini/form | Alto | blocco conservativo di risorse e form quando CSP/base presenti | test_audit.Policy |
| Credenziali/sessione potenzialmente ricomposte dopo chiusura concorrente | Medio | stato closed irreversibile, controllo dopo rete | test_closed_session_no_revival |
| Form con override di destinazione non interpretati | Medio | rifiuto form associati, override e controlli ambigui | test_form_override |
| URL con query potenzialmente segreti nei preferiti | Medio | niente nuovi preferiti con query o sessioni | revisione UI, non cancella vecchi preferiti |
| Native worker poteva inviare segnali ad altri PID o cambiare gruppo | Alto | seccomp restringe segnali, cambio gruppo; stop del gruppo dal controller | probe_process_filter |
| Capture stdout decoder senza limite effettivo su pipe | Alto | file temporaneo privato, RLIMIT_FSIZE e lettura con limite | test codec reali |
| JavaScript esterno non supportato | Funzionale | opt-in, stesso host, hash SRI e MIME, decoder UTF8, nessun accesso rete da JS | test_sri_real_js |
| DASH non supportato | Funzionale | profilo statico ristretto, parser XML senza DTD, stesso host e limiti fMP4 | test_audit.Dash e TLS sintetico |

## Rischi residui (non chiusi)
- Nativo: Landlock e seccomp non sono confini invulnerabili; componenti PDF/media sono codice complesso. Il filtro nativo è una denylist, non una allowlist completa; runtime di sistema leggibile, accesso IPC Unix/audio/display per il player, X11/Xauthority fiduciari. Isolamento totale UI/renderer/trasporto non disponibile.
- JS Duktape ES5.1 e DOM limitato, CSS documentale, niente JS moderno completo, full DOM/HTML/CSS standard, CORS/CSP completa, Web APIs, WebAuthn, OAuth/OIDC/MFA o credenziali reali. Eventi rieseguiti da snapshot, non documenti persistenti.
- DASH/HLS in chiaro e finiti, non adattivi, niente DRM o streaming live. Validazione dei container superficiale, non prova assenza di contenuto ostile.
- Trasporto autonomo congelato: revisione di integrazione, non nuova certificazione crittografica. Provenienza TLS e hash non provano verità delle fonti.
- Non è stata eseguita una verifica completa delle CVE di sistema, un penetration test indipendente, fuzzing esteso o Web Platform Tests. Serve processo aggiornamenti e disclosure coordinata.
- Nessun utilizzo sensibile, password reali, operazioni bancarie o dati personali. Candidato sperimentale, non release universale.

## Gate
Test automatici, reale preflight Landlock, rendering GUI da installazione privata, TLS locale sintetico, riproduzione WAV/WebM/HLS/DASH; nessun test di utenti/servizi reali. Verifica del diff dal freeze e confronto byte-per-byte del trasporto. I risultati si consultano nella pipeline GitHub; non si dichiarano superati prima del risultato.

## Addendum Beta 3 (revisione interna)
- Reso separato il parsing HTML/CSS dei documenti acquisiti; worker seccomp fail-closed con limiti di memoria, CPU, output, timeout e schema di convalida nel controller.
- Serializzate le transizioni della sessione con lock (rete fuori lock), impedendo al risultato tardivo di ricostituire cookie dopo close.
- Profilo HLS master ristretto e scelta di singola variante, non ABR.
- Rimangono le limitazioni documentate; richiesta di revisore distinto in INDEPENDENT_REVIEW.md.

## Addendum Beta 4 — preparazione della revisione umana
- Parser DOM e login in worker seccomp con validazione del protocollo, dell'origine e dei campi; non si esegue HTML non fidato nel controller per queste operazioni.
- Form nascosti/inerti, template, duplicati e profondità eccessiva rifiutati.
- Script indipendente dal trasporto browser per valutare l'OVAL Ubuntu USN via OpenSCAP. Registra hash del feed, versioni runtime e definizioni applicabili; nessuna correzione automatica. Risultati dell'host runner non sono trasferibili al PC dell'utente; un errore o un risultato indeterminato non attestano sicurezza.
- Revisore umano esterno scelto, contatto da fornire. Nessun verdetto indipendente disponibile. Restano moderni standard web, auth avanzata, streaming live/adattivo e isolamento complessivo. Non release universale.
