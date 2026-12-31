# PENSAI LOGOS + STS 1.1 — laboratorio sperimentale

**Non è una release operativa di RC4.** Overlay consultivo derivato da LOGOS 1.0, che resta invariato insieme a SAPIENS, Studio, Hub e al motore. Non è un sistema di traduzione, non formula attestazioni, non genera gate e non apprende. Il registro LOGOS dei 101 concetti in revisione non è unificato arbitrariamente con STS.

## Censimento e criteri (31 dicembre 2026)

- Lessico italiano: 935.807 record e forme normalizzate distinte; 508 esclusi dal filtro tecnico di forma, 935.299 indicizzabili. 16.028 riferimenti a lemmi candidati, non convalidati.
- STS: 1.123.668 record (10 lingue: AR, DE, EN, ES, FR, ID, IT, JA, PT, ZH), 1.123.667 ID validi e distinti; 1 record DE con lemma vuoto in quarantena, identificato per numero di riga e SHA-256. Altri 24 record esclusi per caratteri/limiti tecnici. 1.123.643 sensi indicizzabili.
- 105.610 ancore ILI esplicite distinte nella sorgente; 84.725 condivise da almeno due lingue, 762 da nove. Nessuna inferenza da offset o somiglianza grafica. EN: 206.938 record senza ancora; 3 record collegati esplicitamente a 2 ancore. IT: 44.020 senza ancora. Il corpus originale resta intatto.
- Dieci archivi baseline controllati per SHA-256; manifesto contiene gli hash delle sorgenti normalizzate, conteggi, lacune e quarantena. Le impronte verificano l'identità rispetto a questa fotografia, non l'autenticità indipendente, la fedeltà della derivazione o la correttezza linguistica.
- Database originale STS: zero coordinate assegnate. Geometria G7 e ipotesi teoriche non validate. Definizioni, relazioni grezze e coordinate non vengono importate. Nessuna equivalenza LOGOS↔STS automatica.
- Il corpus lessicale include nomi propri e non ha licenza accertata. Non pubblicare né importare in servizi esterni; non cercare dati personali. I corpus, le esportazioni delle ricerche e gli indici rimangono esclusivamente locali. I filtri tecnici non sono anonimizzazione. Accertare licenze delle singole risorse prima di qualsiasi ridistribuzione.

Collaudo sui due dischi reali in sola lettura: costruzione SQLite in RAM completata (935.299 forme, 1.123.643 sensi, 105.609 ancore indicizzate); ricerca esatta italiana di prova: 4 sensi. Nessuna scrittura sul PC.

## Uso locale (Python 3.10+; nessuna dipendenza esterna)

Con i due dischi montati, indicare il percorso effettivo del file ZIP e della cartella Pensai STS. Il programma costruisce un **nuovo** SQLite in una cartella privata, senza modificare gli archivi originali; rifiuta sovrascritture, verifica hash e conteggi e rimuove un indice incompleto in caso di errore. Riservare spazio disco sufficiente (almeno 2 GB prudenti). Non eseguire su dati sconosciuti o su PC condiviso. Esempio:

```sh
python3 logos_sts/local_index.py build --lexicon "/percorso/122_pensai-lessico-prototipo.zip" --sts-root "/percorso/Pensai STS" --output "$HOME/pensai-logos-sts.sqlite3"
python3 logos_sts/local_index.py lookup --index "$HOME/pensai-logos-sts.sqlite3" --language it --term albero --output "$HOME/sts-albero.json"
```

Nello Studio sperimentale (servito in un'istanza separata di prova), caricare quel JSON nel pannello STS. Il JSON è dichiarato, non firmato: il browser controlla contratto e identità dichiarata del manifesto, non la veridicità di ciò che contiene. Risultati limitati ai primi 20 sensi e 60 candidati con ancora esplicita condivisa dai sensi mostrati; nessuna traduzione certificata. Una ricerca senza risultato significa NON_SO, non inesistenza. La presenza lessicale italiana riguarda una forma, non un senso. Il file importato resta in memoria fino al reset/rimozione, non entra nel payload o audit RC4.

## Collaudi e separazione

```sh
python -m unittest discover -s logos_sts -p test_local_index.py -v
node --test logos_sts/test_model.cjs
python logos_sts/build_ui.py logos/ui.html /tmp/logos-sts-ui.html
cmp logos_sts/ui.html /tmp/logos-sts-ui.html
```

Workflow dedicato: hash RC4, diff delle cartelle congelate, ricostruzione delle UI, regressione Rust/Python, browser end-to-end con richieste RC4 byte-identiche prima/dopo consultazione, nessun invio esterno e rifiuto di campi gate. Non include dati originali o installer; non distribuisce né avvia un servizio sul PC.
