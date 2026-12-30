# PENSAI MCDA

PENSAI MCDA è un sistema di supporto decisionale multicriterio con governance, criteri misurabili, controllo umano e registro verificabile.

## Contenuto

Il file `PENSAI_MCDA_0.2_HANDOFF_COMPLETO.zip` contiene:

- governance Python;
- motore Rust RC2;
- contratti JSON;
- test e fixture;
- esempi;
- documentazione tecnica;
- manifest di integrità.

## Stato

Il pacchetto è una baseline tecnica avanzata. Prima di un uso operativo devono essere completati il collaudo locale Rust, la verifica della governance, il test della UI e la revisione umana della policy.

Il motore può restituire una raccomandazione provvisoria o un’astensione. Non autorizza esecuzioni automatiche e non sostituisce la responsabilità umana.

## Principi

- vincoli conformi, non conformi o ignoti;
- violazioni non compensabili dal punteggio;
- gestione esplicita dell’incertezza;
- non intervento valutabile;
- pesi e criteri documentati;
- audit e rollback;
- nessuna decisione automatica ad alto impatto.

## Provenienza

Il pacchetto è distribuito con manifest SHA-256. Verificare sempre l’integrità dell’archivio prima dell’uso.

## Licenza

Il progetto usa la **PENSAI Attribution License 1.0**. Consultare `LICENSE` per le condizioni di utilizzo e attribuzione.


## Candidato RC3 operativo (branch separata)

Il percorso [operational/](operational/) contiene la baseline Python recuperata, i sorgenti
Rust RC2, la proposta di gate sicurezza e il servizio locale con verifica Python/Rust.
Vedi [gate di rilascio](operational/RELEASE_GATE.md). Il candidato non è una release certificata.
