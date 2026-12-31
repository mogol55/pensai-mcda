# PENSAI GOVERNANCE 1.0 — laboratorio

Versione separata del 31 dicembre 2026, derivata da LOGOS + STS 1.1 at `7c75028f3573a9c05a45339bdabc0e31aed3abba`. Motore RC4 congelato a `b0a36cf064c6aa9053db14c8f15e8e5838156aaa`. Nessun merge, installazione, servizio esterno o trattamento di casi reali. TRA resta un ramo sperimentale separato, non è incluso in questa baseline.

## Finalità e limiti

PENSAI GOVERNANCE è un registro consultivo e di preparazione alle verifiche, non un motore normativo, una certificazione, un parere legale, un sistema di autenticazione delle attestazioni o una autorizzazione. Il catalogo copre **36 controlli trasversali** con riferimenti selezionati a AI Act, NIST AI RMF 1.0, ISO/IEC 42001 e 23894, OECD e GDPR (non una trascrizione integrale o una checklist esaustiva delle norme). Le fonti sono riferimenti pubblici, non sono state ricontrollate in tempo reale; verificare testo consolidato, modifiche, atti applicativi, standard armonizzati e percorsi pertinenti prima del rilascio. ISO è protetta da copyright: nessuna riproduzione delle clausole; il confronto dettagliato richiede accesso autorizzato alle edizioni applicabili.

La classificazione AI Act, la destinazione d'uso e i ruoli vanno determinati da persone competenti; il carattere deterministico da solo non prova esclusione, e una raccomandazione può influire su un uso ad alto rischio. Anche la sola demo pubblica merita valutazione separata; l'uso personale o sperimentale non è una deroga universale. GDPR dipende dal trattamento e dal contesto; dati pseudonimi possono essere personali. Il registro non contiene informazioni sul caso, identità, nome, email o testo libero.

- `catalog.json`: matrice, riferimenti, ruolo proposto, lacune e azioni.
- `evidence.json`: 17 file Git identificati per commit, percorso e blob; l'identità prova il contenuto atteso, non l'efficacia o autenticità delle dichiarazioni.
- `risks.json`: 12 rischi iniziali proposti, non misurati.
- `governance.py`: CLI offline, contratto rigoroso, report senza dati personali, no sovrascrittura, permessi 0600 per nuovi file. Nessuna autorizzazione automatica.
- `ui.html`: overlay Studio indipendente, filtri per framework/stato; nessun invio al motore o modifica di dati, gate, audit o punteggi. Non presenta i dossier CLI come conformità.
- `PROCEDURES.md`: piano di gestione e prove di accettazione umana.

Stati baseline: TECHNICAL = evidenza limitata a un controllo tecnico; PARTIAL = parte di un controllo presente; OPEN = lacuna o nessuna evidenza sufficiente. Nessuno significa conforme. Stati dossier: OPEN, IN_PROGRESS, REVIEW_DECLARED, NOT_APPLICABLE_DECLARED; il digest esterno e ruolo sono dichiarati, non verificati né firmati. Il ruolo non può coincidere con il ruolo proposto nel catalogo, ma questo **non prova l'indipendenza reale**. L'hash non certifica il documento esterno. Il report segnala sempre necessità di revisione umana e mantiene `execution_authorized: false`, `legal_conformity: NOT_DETERMINED`.

## Uso locale

Con una copia Git del ramo di prova verificata, Python 3.10+ e Git:

```sh
python3 governance/governance.py verify --repo .
python3 governance/governance.py template --out "$HOME/pensai-governance-dossier.json"
python3 governance/governance.py assess --repo . --input "$HOME/pensai-governance-dossier.json" --out "$HOME/pensai-governance-report.json"
```

Per compilare il dossier conservare privatamente gli artefatti esterni, registrare solo SHA-256, ruolo dichiarato e data. Non introdurre nomi o dati reali. Inizialmente tutti i 36 controlli dossier sono OPEN (indipendentemente dall'evidenza tecnica baseline) e i rischi UNASSESSED. Per un trattamento del rischio indicare severity e likelihood prima e dopo (interi ordinali 1–5); il prodotto è uno strumento di triage non calibrato, non una probabilità. Residuo con severità >=4 o prodotto >=12 richiede escalation, e anche un valore minore rimane da sottoporre a revisione umana. Criteri proposti da approvare; non equivalgono a soglie RC4.

La verifica Git controlla oggetti del commit, HEAD e file locali. Non verifica commit firmati, host compromesso, autenticità di soggetti o attestazioni. L'opzione --repo è facoltativa per assessment da artifact; se omessa il report indica NOT_CHECKED. Il pacchetto non è un installer e non contiene i corpus.
