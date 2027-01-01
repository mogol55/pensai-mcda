# PENSAI Site Guardian 3.0.0 — antiregressione

Registro pubblico di riferimento per [PENSAI.EU](https://pensai.eu), avviato il 1 gennaio 2027. Il pacchetto ZIP è quello installato e attivato dal titolare, conservato senza ricostruzione. Il codice sorgente estratto coincide byte per byte con il pacchetto.

## Riferimento iniziale

| Campo | Valore |
|---|---|
| Data di acquisizione | 2027-01-01T15:18:59+00:00 (16:18:59 in Italia) |
| ID | 6f4b8957-6609-4bc3-89e9-30be5bf8c2dc |
| SHA-256 riferimento e osservazione | `0c619212f1b32a0be494a39cfe08c8bb218ccc81b36aff025fb26ae210447a60` |
| Esito riportato dal titolare | COINCIDE_LOCALMENTE |
| Controlli obbligatori | 20/20 presenti |
| Delta | 0 in tutti i 7 ambiti |
| Inventario | 43 documenti pubblici non protetti, 18 voci del menu principale incl. figli, 10 componenti plugin, 4 temi |

Il [registro JSON pubblico](reference-2027-01-01.json) conserva i metadati sopra, non il JSON amministrativo originale, i contenuti del sito, il database, le credenziali o i backup. Le impronte del sito provengono dal pannello comunicato dal titolare e non sono state ricalcolate indipendentemente dal database. La coincidenza è locale e non certifica disponibilità HTTP, sicurezza, autenticità dell'audit o ripristinabilità del backup. Il backup e il riferimento integrale restano sotto custodia del titolare.

## Pacchetto riproducibile e controllo

- [ZIP originale installabile](PENSAI-Site-Guardian-3.0.0.zip) (SHA-256: `2661c721dd5cf29cc664f79dde47cd1f2881a284d7f0b67f2a2629121d7bbe14`).
- [Sorgenti esatti](pensai-link-guard/) con cartella WordPress invariata per mantenere il registro già esistente.
- [Manifest SHA-256](SHA256SUMS). Da questa directory: `sha256sum -c SHA256SUMS`; `python3 tests/verify-package.py`; `php tests/test-antiregression.php`.
- Il workflow Site Guardian verifica integrità, corrispondenza ZIP/sorgenti, sintassi PHP e casi sintetici delle funzioni di confronto e dei vincoli di promozione. Non avvia WordPress, non interroga il sito e non distribuisce file. Questi test non sostituiscono il collaudo operativo.

## Procedura per le evoluzioni

1. Prima di ogni modifica: backup WordPress separato ed esportazione locale del riferimento, poi verifica Site Guardian.
2. In presenza di una differenza: esaminare il delta, esportare il caso RC4 e conservare Decision Record e audit originali. Il riferimento locale misura variazioni, non attribuisce da solo rischi o punteggi.
3. Valutare esclusivamente nel [motore PENSAI MCDA RC4 congelato](https://github.com/mogol55/pensai-mcda/tree/b0a36cf064c6aa9053db14c8f15e8e5838156aaa/operational). Non duplicare il motore nel plugin e non usare la demo semplificata per lo scambio dei record.
4. Approvazione umana separata, intervento reversibile e post-check locale più prova dei percorsi pubblici. In assenza di evidenze sufficienti: sospendere.
5. Una nuova baseline richiede i vincoli del plugin e la conferma umana; conservare la precedente. Per l'archivio GitHub aggiungere un nuovo record in un commit distinto, senza riscrivere il precedente.

Il plugin rileva scostamenti nell'inventario osservato; non impedisce ogni regressione e non effettua ripristini o interventi automatici. Il rischio deve tendere a zero attraverso valutazione, mitigazione e controllo; il rischio nullo non è presunto raggiungibile né certificabile. Nessuna autorizzazione automatica alla modifica del sito.
