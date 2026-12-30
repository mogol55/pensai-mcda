# PENSAI MCDA 0.2 RC3 — gate di rilascio (30 dicembre 2026)

**Stato: candidato locale, NO-GO operativo finché i gate non sono superati.**
Non modifica l'archivio congelato e non autorizza alcuna azione.

## Provenienza e cambiamenti
- Baseline Python unificata RC2 recuperata dall'archivio congelato: SHA-256
  `0645be9e399ad4c788012bdab83476d1252511ff567d6d8e2a3fb8277ddb8e0f`.
  I sei file di governance erano byte per byte identici alle copie del pacchetto pubblico.
- Nucleo matematico Python e sorgenti Rust RC2 lasciati invariati; manifest integrità Rust originale
  conservato come storico, quello nuovo verifica ciò che è effettivamente presente.
- Governance 0.2.1 / software 0.2.0rc3: gate esplicito `safety` obbligatorio (`PASS`, `FAIL`, `UNKNOWN`).
  FAIL/UNKNOWN escludono prima del calcolo; il campo mancante è input invalido. Nessuna soglia arbitraria;
  il responsabile umano deve definire criteri di sicurezza adeguati al caso. PASS è una dichiarazione,
  non un accertamento del sistema. Le soglie fondative di rischio, punteggio e confidenza sono invariate.
- Il servizio Python è l'unico punto decisionale. In modalità integrata richiede Rust per confermare
  in modo indipendente il risultato diagnostico relativo alle sole opzioni ammesse dai gate.
  Rust non attesta la governance, non sceglie e non autorizza azioni. Fallimento, timeout o divergenza
  producono un errore senza emettere raccomandazione e senza appendere un evento decisionale.
  Il confronto richiede stessa policy (digest), stesso stato, vincitore, parità e concordanza e
  scostamento assoluto massimo di 1e-12 per score/contributi/TOPSIS; nessuna tolleranza aggiunta alle soglie.
- La UI locale usa il servizio governato, espone sicurezza e verifica Rust; una modifica dell'input
  invalida l'esito visibile. Le attestazioni dell'esempio sono fittizie.
- Gli originali storici `legacy/pensai_0_1` sono mantenuti nell'archivio conservato, non sono necessari
  al runtime o pubblicati nuovamente. Al collaudo locale dell'archivio la verifica degli hash legacy è stata eseguita.

## Avvio in ambiente autorizzato
Python >=3.10, Rust >=1.85, Cargo, accesso a crates.io al primo build; Chromium per E2E.

```bash
cd operational
bash collauda.sh
bash avvia.sh
```

Aprire http://127.0.0.1:8766/. Il launcher richiede un binario Rust release e assenza di divergenze
per ogni richiesta. Usa un nuovo database locale, non riutilizzare quello della baseline.
Il server è solo loopback; non esporre pubblicamente, non immettere PII, non usarlo per decisioni
vincolanti o ad alto impatto. La modalità Python senza Rust è soltanto sviluppo (metadato NOT_REQUESTED).
L'eventuale token API autentica l'API; la UI originale non gestisce token.
La verifica di audit rileva alterazioni locali, ma per troncamenti/riscritture integrali serve un'ancora esterna fidata.
Il controllo umano, le evidenze autentiche e la revisione indipendente sono condizioni distinte dai test.

## Gate prima di merge e rilascio
- [x] Recupero baseline autenticato rispetto all'hash del congelamento; 90 test originali passati localmente.
- [x] RC3 Python: suite locale 98 test rilevati, 97 superati, 1 saltato (binario Rust assente);
  test espliciti del veto sicurezza e mock del confine Rust, zero errori.
- [x] JavaScript UI: controllo di sintassi.
- [x] Dopo il completamento del candidato demo: 101 test locali rilevati, 99 superati, 2 saltati perché il binario Rust non è disponibile localmente; i test con binario reale sono eseguiti in CI.
- [x] Cargo.lock generato sul runner e recuperato tramite artifact verificato (31 pacchetti, SHA-256 `25927d0793627171c1e4453000b9f1629f709da9e5e685e8d46482e5c46fdeaf`); registrato per ripetere build/test con --locked.
- [x] Primo runner: build release riuscita, 15/15 test Rust e 8/8 test del bridge, incluso il binario reale su 8 scenari. [Run 52747076862](https://github.com/mogol55/pensai-mcda/actions/runs/52747076862).
- [ ] Ripetizione della suite sulla revisione con lockfile committato.
- [ ] Browser E2E: runner Ubuntu 24.04 installa Chromium ed esegue il primo scenario; il secondo run ha rilevato un’etichetta non risolta sul gate sicurezza. La UI ora espone aria-label esplicite; verifica da ripetere.
- [ ] Revisione umana della policy 0.2.1 e approvazione esplicita per il rilascio.
- [ ] Verifica installazione locale e pilotaggio a basso rischio, con rollback e monitoraggio.
- [ ] Demo sintetica CPU predisposta in hf_demo/ con immagine Docker separata e verifica reale Rust; completare test immagine, revisione dipendenze e approvazione umana prima di aggiornare Hugging Face. Non pubblicare l’API loopback.

La baseline e la demo pubblica esistente restano invariate. Nessuna certificazione.
