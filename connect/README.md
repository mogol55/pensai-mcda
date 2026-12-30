# PENSAI CONNECT 0.1 — pilot locale reversibile

Base: Studio 0.1 (c7818562c7b323ad5525fd03aa6382342ec1ad6b).
Motore congelato: RC4 (b0a36cf064c6aa9053db14c8f15e8e5838156aaa).
Nessun file sotto `operational/` viene modificato nel repository.
L'installazione locale sostituisce unicamente il file HTML già previsto da RC4,
verifica il pacchetto originale, tutti i file non-UI, health e audit prima/dopo.

## Contratti e limiti

- **RISOLVO 2.2:** importare l'export del risultato JSON, non il registro. I cinque
  giudizi dichiarati interi 0–10 diventano 0–1 (convenienza e rapidità sono benefici).
  Le stime diventano ignote; nessuna raccomandazione, PASS, rischio, confidenza o
  soglia ereditaria. Fattibilità negativa resta FAIL. Occorre riesaminare vincoli,
  scadenza, priorità, attestazioni e alternative. Esclusi i casi dichiarati sensibili,
  urgenti o critici; solo pilot volontario fittizio o a basso rischio, senza PII.
- **Browser 1.1.1:** importare dossier JSON del provider, eventualmente dentro
  `provider_result`. Nessun fetching, DNS, estratto, punteggio o attestazione
  automatica. URL sintatticamente filtrati; non certificano la fonte. Collegamento
  esplicito con ID derivato da SHA-256, stato UNDETERMINED, revisore vuoto e
  indipendenza falsa. Dati di pagina non inviati a RC4.
- **Archivio esperienza 0.1:** esportazione volontaria solo se esito Rust/Python
  MATCHED, senza autorizzazione esecutiva, e testa audit RC4 ancora corrispondente.
  Capsule con metadati minimi e hash, non testo caso, valutazioni, titoli, URL o
  attestazioni. L'hash rileva alterazioni accidentali, non autentica la provenienza.
  CLI SQLite separata, append-only logico con verifica catena; feedback umano
  dichiarato, non aggiornamento automatico del motore. Non migra archivi storici.
  Niente dati reali riservati, nessun uso medico, legale o finanziario vincolante.

## Verifiche svolte

Browser storico: 13/13 test isolati, rete vietata e provider simulato.
RISOLVO 2.2: 37/37 test di engine, adaptive, evidence-ledger, trusted-sources,
su Node 24 (Node del PC non offre Web Crypto): worker/deploy non validati.
Adapter: 10 test; archivio: 5 test.
I fixture nel repository sono esclusivamente sintetici.
Le prove CI ripetono i controlli RC4, Studio e Connect con Chromium.

Gli altri componenti censiti rimangono separati: Foundation e Core Unico
storici non sostituiscono RC4, l'adattatore storico non è validato per RC4,
Orchestrator ha dipendenza Pydantic 2 da risolvere su copia, directory Layer
vuota. Non validati i flussi nativi worker/browser su rete reale, l'archivio
storico e la compatibilità completa fra versioni. Nessun deploy pubblico.

## Uso locale — consolidamento 0.2.2 RC4

Questa versione consolida Hub e Hardening dopo tre audit indipendenti; non viene installata automaticamente.
Usare solo il pacchetto completo verificato, con la struttura connect/, hub/,
hardening/; i vecchi comandi di installazione 0.1/0.2 sono superati.
Vedere [registro audit e procedura](../hardening/AUDIT-REGISTER.md).

```bash
python3 hardening/install.py --target connect --check
# Dopo revisione e durante una finestra senza valutazioni:
python3 hardening/install.py --target connect --maintenance
# Ripristino reversibile:
python3 hardening/install.py --target connect --maintenance --restore
```

Aprire direttamente http://127.0.0.1:8766/ . Importare solo dati sintetici,
riesaminare manualmente ogni campo e valutare solo su comando esplicito.
Le CLI sono installate in data/hardening-0.2.2/. Il database esperienza
precedente resta separato; nessuna migrazione automatica. Il checkpoint
esterno è opzionale e non autentica la provenienza dell'esito.
