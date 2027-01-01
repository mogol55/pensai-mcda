# Audit indipendente — PENSAI Browser 1.0 Beta 3 (gate di rilascio, issue #16)

**Revisore:** assistente Z.ai (GLM) — revisore indipendente delle PR #4, #5 e #6 dello stesso repository; nessun coinvolgimento nella scrittura del codice Browser (redatto dal proprietario con assistenza ChatGPT, come dichiarato nei crediti). **Indipendenza: dichiarata e verificabile dalla cronologia.**
**Commit auditato:** `8685ae4eba524029ff192fad59bf7c48fb7909c6` (ramo `browser-review/1.0-beta3-rc4`), 31/12/2026
**Data audit:** 31/12/2026 · **Metodo:** revisione integrale del codice (~3.500 righe, 27 file), riesecuzione della suite del progetto, 70 probe avversariali originali offline, verifica hash e invarianti, verifica stato CI
**Ambiente:** sandbox Linux isolato, Python 3.12.16, kernel 5.10 (senza Landlock ABI 3, Duktape, seccomp, Tk, Poppler, FFmpeg). Nessuna chiamata di rete effettuata dall'audit, dati sintetici, nessuna credenziale reale — come richiesto dal mandato.

---

## 1. Verdetto

**ESITO: FAVOREVOLE per l'ambito dichiarato (beta documentale sperimentale). Nessun rilievo di severità critica, alta o media. Sei rilievi di severità bassa/informativa, tutti coerenti con limiti già dichiarati dal progetto o raccomandazioni di miglioramento.**

Il gate di rilascio dell'issue #16 prevede cinque passi: (1) identificazione del revisore ✓ questo report; (2) report verificabile con evidenze riproducibili ✓; (3) correzione dei rilievi critici/altri — **nessuno trovato**; (4) accettazione umana dei rischi residuali — resta al proprietario; (5) decisione di rilascio esplicita e perimetro d'uso — resta al proprietario. **Questo audit non autorizza da solo la release definitiva** (il perimetro dichiarato resta: beta sperimentale documentale, nessun dato sensibile o credenziale reale).

---

## 2. Invarianti verificate (tutte confermate)

| Invariante dichiarata | Verifica | Esito |
|---|---|---|
| RC4 (`operational/`) invariato | `git diff b0a36cf..HEAD -- operational` | ✅ vuoto |
| Motore di navigazione (`navigator/`) invariato | diff vs merge-base del ramo navigator | ✅ invariato |
| Trasporto HTTPS autonomo byte-identico | `cmp browser_active/engine.py navigator_daily/engine.py` | ✅ **identico** |
| Hash del motore pinnato | SHA-256 `engine.py` = `7344fa…94fc753` (come in INDEPENDENT_REVIEW.md) | ✅ coincide |
| Delta dal freeze limitato a `browser_active/` + workflow | diff vs Beta 2 `b5e2d15` (la CI lo impone con `git diff --exit-code`) | ✅ confermato |
| `engine.py` invariato dalla baseline Beta 2 | diff vs `b5e2d15` | ✅ invariato |

## 3. Test del progetto rieseguiti (indipendente)

**80 test: 65 superati, 12 errori, 3 skip.**
- I **12 errori** sono tutti ambientali e **fail-closed**: 4× `JS_SANDBOX_O_INTERPRETE_NON_DISPONIBILI` (Duktape assente), 8× `PARSER_SANDBOX_O_RENDERING_FALLITO` (sandbox parser non disponibile). Nessun errore rivela un difetto del codice; rifiutare invece di degradare è il comportamento corretto (il README stesso istruisce a non installare in questi casi).
- I **3 skip** sono onestamente etichettati («Landlock ABI 3 non disponibile sul runner»): questo sandbox ha kernel 5.10.
- La CI sul commit esatto (`8685ae4`) risulta **verde** (run del 31/12/2026, con preflight Landlock reale, xvfb, media sintetici reali, TLS locale, installazione) — **corroborazione** delle parti che questo ambiente non può eseguire, non sostituzione della verifica indipendente.

## 4. Probe avversariali originali — 70/70 superati

**A) Policy URL / SSRF (26)** — rifiutati: schema non-HTTPS, IP locali (decimale, esadecimale, IPv6 loopback, IPv6 mappato), localhost, suffissi interni/onion, credenziali nell'URL, porte non standard, punto finale dell'host, spazi, percorso ambiguo, traversal `%2e%2e`, encoding invalido, backslash, `javascript:`, `file:`, vuoto, host/URL eccessivi. Accettati correttamente: URL normali, schema implicito, sotto-percorsi con query. **IDN** convertito in punycode (`xn--…`) — comportamento standard, vedi rilievo R1.

**B) Cookie jar (7)** — richiesti Secure+HttpOnly; `Domain=` rifiutato; `__Host-` con Path≠/ rifiutato; origine diversa rifiutata; massimo 32 cookie; path matching RFC-approx corretto; durata limitata a 1 ora.

**C) Credenziali Basic (12)** — challenge riconosciuta; Authorization inviata **solo alla URL esatta della challenge** (mai ad altre URL, mai ai POST); authenticate su URL diversa rifiutato; sessione chiusa irreversibile (richieste e authenticate rifiutati, credenziali e cookie cancellati); credenziali invalide rifiutate (vuote, due-punti, caratteri di controllo, eccesso lunghezza).

**D) Redirect (3)** — redirect verso altro dominio rifiutato; ciclo interrotto; **POST 307/308 rifiutato** (nessuna riesecuzione implicita del corpo).

**E) SRI (4)** — hash errato rifiutato (confronto timing-safe `hmac.compare_digest`); algoritmo/hash non corrispondenti rifiutati; CSP blocca gli script; **script esterno da host diverso rifiutato** (`RISORSA_ALTRO_DOMINIO`).

**F) Form di login (6)** — form valido riconosciuto; cross-origin non proposto; `formaction` override non proposto; senza password ignorato; soppresso da CSP meta.

**G) Policy CSP/base (4)** — CSP meta, CSP header e `<base>` rilevati; documento pulito senza restrizioni.

**H) Installer (7)** — `quoted()` neutralizza virgolette, `$`, backtick, backslash nel launcher `.desktop`; rifiuta newline e NUL.

**I) Limiti worker (1)** — output del worker di sessione limitato a 2×MAX.

**Verifiche statiche di concerto:** HLS stesso host, max 60 segmenti, 8 MiB/segmento, 128 MiB totali, 120 s (come dichiarato); DASH stessi limiti; worker JS con **allowlist seccomp fail-closed** (a differenza del confinamento nativo, che è denylist — dichiarato); DNS: tutte le risposte di `getaddrinfo` devono essere IP pubblici, IPv6 solo 2000::/3 globale senza 6to4/teredo/mappati; **DNS pinning**: la connessione usa l'indirizzo verificato, non una nuova risoluzione; TLS con contesto di default (verifica certificato + SNI).

## 5. Rilievi

**Nessun rilievo critico, alto o medio.**

| # | Severità | Rilievo | Raccomandazione |
|---|---|---|---|
| R1 | Bassa | IDN convertiti in punycode senza segnalazione: possibile aspetto omografo a livello di visualizzazione (vale per ogni browser; il livello UI non è verificabile in questo ambiente headless) | Mostrare in UI la forma punycode (o un avviso) per host con caratteri non ASCII |
| R2 | Info | Confinamento nativo = **denylist** seccomp + Landlock, non allowlist completa (auto-dichiarato in SECURITY_AUDIT.md) | Evoluzione futura: allowlist per i processi nativi PDF/immagini/player |
| R3 | Info | X11/Xauthority/IPC desktop restano superficie di fiducia per il player (auto-dichiarato) | Documentato correttamente; nessuna azione immediata |
| R4 | Info | Parsing Set-Cookie parziale (max 16 header, un cookie per riga, durata ulteriormente limitata a 1 h): conformità RFC 6265 parziale, coerente con l'ambito sperimentale | Documentato; nessuna azione immediata |
| R5 | Info | Catena di approvvensionamento: la CI fa l'inventario dei pacchetti (dpkg-query) ma non c'è scansione automatica di advisory/CVE né politica di aggiornamento automatizzata (già elencato nei rischi residui del progetto) | Aggiungere alla CI un passo di scansione advisory (es. controllo distro) e una politica di manutenzione documentata |
| R6 | Info | Nessun test di compatibilità Web Platform Tests (auto-dichiarato: «non attestare standard non implementati» — rispettato) | Necessario solo per l'ambito «browser universale», non per il perimetro documentale attuale |

## 6. Limiti di questo audit (dichiarati)

1. **Non rieseguiti da me in questo ambiente** (mancano le dipendenze native): confinamento Landlock/seccomp reale, interprete Duktape, pipeline media (PDF/immagini/FFmpeg), UI desktop reale, sessioni TLS reali. Per queste parti: revisione statica del codice + test fail-closed osservati + CI verde sul commit esatto come corroborazione.
2. **Stato CI verificato** dalla pagina pubblica Actions (run verde sul commit auditato); i log dettagliati non sono stati scaricati.
3. **Nessun fuzzing esteso, penetration test con rete reale, o verifica CVE della distro** — fuori dal perimetro di questo ambiente isolato, come da mandato (nessun test contro terzi).
4. Le prove native della CI (Landlock preflight, media reali) restano **affermazioni corroborate ma non indipendentemente riprodotte** qui.

## 7. Trasparenza del processo

- Un falso positivo mio, corretto in itinere: mi aspettavo il rifiuto degli URL IDN, ma la conversione punycode è comportamento standard, non una vulnerabilità (riclassificato come rilievo R1 a livello display).
- Tre bug nei miei probe (firma del mock del trasporto, definizione di fabbrica dei fake, attesa errata) — tutti corretti con riesecuzione pulita; nessun esito è stato riportato prima della correzione.

## 8. Conclusione per il gate

Il candidato Beta 3 rispetta le invarianti dichiarate, respinge tutti i 70 attacchi offline sperimentati nei confini critici (URL/SSRF, credenziali, cookie, redirect, SRI, form, installer) e dichiara onestamente i propri limiti — dichiarazioni che il codice conferma. **Parere favorevole alla chiusura del passo 2 del gate.** I passi 4–5 (accettazione dei rischi residuali e decisione di rilascio) spettano al responsabile umano; l'ambito resta, come da autodichiarazione, **beta documentale sperimentale**: nessun dato sensibile, nessuna credenziale reale, nessuna pretesa di browser universale.

*Probe riutilizzabili: `scripts/probe_browser.py` (70 controlli, offline). Clone del commit auditato: rami `browser-*` di mogol55/pensai-mcda.*
