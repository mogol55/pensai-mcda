# PENSAI HUB 0.2 — integrazione locale, reversibile

Base: Connect 0.1 (d121ec991c0d7fa24849278aaf16d7b4a6b849ef).
RC4 congelato: b0a36cf064c6aa9053db14c8f15e8e5838156aaa.
Nessun file sotto operational/ modificato nel repository. L'overlay locale
sostituisce solo HTML; backup, hash e verifica health/audit prima e dopo.

## Componenti e contratti supportati

- Studio / Connect: flusso originale RC4, JSON RISOLVO 2.2, dossier Browser.
- Worker: singola registrazione nativa esportata; ricalcolo degli hash report
  ed entry, non autenticazione della catena completa o delle attestazioni.
- Orchestrator: pacchetto storico 1.0, runtime 1.3.0, contratto 1.0.0.
  Risultato generale raccomandato, non critico, rischio <=0.7. Conserva
  efficacia/fattibilità/rapidità dichiarate; sicurezza numerica ignota,
  nessuna conversione 1-rischio e nessuna importazione di autorizzazioni.
- Layer 1.0: risultato nativo dichiarato a basso rischio; criteri e pesi
  sono una bozza. Protocollo PAP 1.0: pacchetto singolo o JSON `{"packets":[]}`
  in ordine di emissione; controlli strutturali L0–L5, un request ID,
  revisioni consecutive fino a tre, dipendenze a monte e correnti,
  READY/REVIEW/BLOCKED. Se associato e incompleto blocca l'invio in UI;
  nessun PASS RC4 nasce dal PAP. L6–L8 storici non autorizzano azioni.
- Foundation 0.1.0: esito raccomandato e non critico, giudizi dichiarati;
  nessun gate positivo o evidenza.
- Core Unico: input nativo contratto 1.0, priorità low/normal, rubric con
  basis point 10000, minimi assoluti, senza percentili, override o hash
  registrato. Le violazioni note sono marcate FAIL logica in RC4, nessuna
  equivalenza con penalità/affidabilità/ranking del Core.
- Browser: launcher locale dedicato, verifica SHA-256 dei tre file nativi,
  dipendenze Playwright 1.51.0 isolate e Chrome presente sul PC, una URL HTTPS
  esplicita, JavaScript disattivato, senza login/moduli, niente link/estratti
  esportati. Raccogliere solo da host pubblici noti e affidabili: controllo
  preliminare DNS non è isolamento di rete completo. Non invia il caso.
- Memoria storica: inventario in sola lettura SQLite, schema esatto,
  quick_check, nessun WAL/journal pendente, hash prima/dopo, conteggi e stati
  dichiarati soltanto, nessun testo, record ID o nota. Non modifica
  l'originale e non migra punteggi/ricompense/lezioni. Caricabile in Hub.
- Archivio Hub 0.2: nuovo database privato con application_id distinto,
  catena SHA-256, accetta capsule 0.1/0.2 (non apre database storici
  o Connect 0.1). Riepilogo minimo e feedback dichiarato, non apprendimento.
  Il formato 0.1 resta per casi manuali/RISOLVO senza PAP, formato 0.2 per
  nuove origini o PAP. Hash non autentica attore, relazione col caso o verità.

In tutti gli import, esplicita conferma umana, priorità/soglia/rischio/confidenza
da ricompilare, evidenze e gate RC4 da verificare. Le fonti e gli esiti
storici non certificano nulla. Solo casi fittizi o sperimentali a basso rischio
senza dati personali; nessuna decisione medico-legale-finanziaria vincolante.
Gli adattatori sono intenzionalmente parziali, non un motore concorrente.

## Validazione

Su copie isolate: Foundation 33/33; Core Unico 10/10; Browser 13/13 con mock;
RISOLVO 2.2 e Worker 41/41 su Node 24, build locale e D1 in memoria,
rete simulata e nessun deploy. Layer 14/14, Benchmark 1.1 15/15 (test
strutturali/sintetici, non verifica intermodello). Orchestrator 34/34 con
Pydantic 2.9.2, FastAPI 0.115.14, Uvicorn 0.30.6, Cryptography 43.0.3,
HTTPX 0.27.2: recupero librerie già presenti senza modificare il disco.
Test tamper AES-GCM separato con XOR; la prova storica che sostituisce
l'ultimo byte con 'x' può non alterarlo. Browser live: una pagina pubblica
example.org, HTTP 200, fonte esplicitamente non verificata, dipendenze
temporanee pulite (driver storico incompleto). Nessuna chiave adoperata.
La CI include i test core, Studio, Connect e Hub, solo fixture sintetiche.

Limiti: niente pubblicazione del Worker (header identità richiede gateway
fidato), niente server Orchestrator storico in produzione (persistenza raw,
sessione locale e pipeline proprie), niente automazione distribuita PAP,
niente sostituzione di fonti/attestazioni, niente replay integrale di archivi
storici. Tutto resta pilot locale; nessuna licenza storica presunta.

## Uso locale — consolidamento 0.2.2 RC4

Questa versione consolida Hub e Hardening dopo tre audit indipendenti; non viene installata automaticamente.
Usare solo il pacchetto completo verificato, con la struttura connect/, hub/,
hardening/; i vecchi comandi di installazione 0.1/0.2 sono superati.
Vedere [registro audit e procedura](../hardening/AUDIT-REGISTER.md).

```bash
python3 hardening/install.py --target hub --check
# Dopo revisione e durante una finestra senza valutazioni:
python3 hardening/install.py --target hub --maintenance
# Ripristino reversibile:
python3 hardening/install.py --target hub --maintenance --restore
```

Aprire direttamente http://127.0.0.1:8766/ . Importare solo dati sintetici,
riesaminare manualmente ogni campo e valutare solo su comando esplicito.
Le CLI sono installate in data/hardening-0.2.2/. Il database esperienza
precedente resta separato; nessuna migrazione automatica. Il checkpoint
esterno è opzionale e non autentica la provenienza dell'esito.
