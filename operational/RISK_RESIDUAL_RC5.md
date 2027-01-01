# RC5 — candidato rischio residuo

Vedi la [regola fondativa proposta](../governance/RISK-RESIDUAL.md).
Questa revisione è isolata dal repository di consolidamento RC4.
La policy precedente resta disponibile dal commit immutabile
`b0a36cf064c6aa9053db14c8f15e8e5838156aaa`.

## Contratto e comportamento

`risk_level` è uno scalare dichiarato nell'intervallo aperto a sinistra
`(0, 1]`, oppure null. Zero rifiutato con
`zero_residual_risk_forbidden` anche per alternative già escluse, prima dello
scoring, di Rust e dell'append decisionale. Il nuovo gate richiesto
`risk_minimization` ha stati PASS, FAIL, UNKNOWN. Manca una valutazione o
il gate non passa: nessun punteggio per quell'alternativa. Non si stima un
rischio, non si imputa un epsilon e non si conferiscono autorizzazioni.
Le soglie fondative di revisione sono invariate.

I contratti JSON governati, l'esempio sintetico, l'interfaccia locale
e il pacchetto di test sono aggiornati. Il sotto-contratto di scoring e i
sorgenti Rust RC2 sono invariati; la verifica Rust riguarda SAW/TOPSIS,
non la realtà delle attestazioni. I valori estremamente piccoli ma positivi
sono formalmente accettati, non certificati.

## Test e rilascio

- Verificare suite Python con il binario Rust RC2 pubblicato e verificato:
  `PENSAI_REQUIRE_RUST=1 PENSAI_RUST_BIN=/path/to/pensai-mcda python3 -m unittest discover -s tests -v`.
- Verificare interfaccia locale `python3 tests/ui_smoke.py` con stessa configurazione.
- Il nuovo audit predefinito è `pensai_mcda_rc5_audit.sqlite3`. Non usare
  il DB RC4 come audit del candidato. Nessuna modifica o migrazione automatica
  del vecchio archivio. Il ramo del candidato non è autorizzato per produzione.

## Migrazione esplicitamente separata

RC4, gli overlay Studio/Connect/Hub, Hardening e il registro Site Guardian
conservano i propri pin e non possono essere promossi implicitamente.
Prima di una eventuale adozione: audit indipendente, CI candidata dedicata,
nuovi contratti/fixture e aggiornamento versionato degli adattatori;
validazione integrata, rollback e revisione del responsabile umano.
Non pubblicare la demo Gradio storica; la versione in uso non è aggiornata
da questo ramo. I documenti di RC3/RC4 sono storia del progetto e non
certificano RC5. Mai migrare o riscrivere i Decision Record esistenti.
