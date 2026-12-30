# Pilot locale controllato RC3 — approvazione umana necessaria
Obiettivo: verificare installabilità, comportamento e audit su Linux Mint x86_64,
senza modificare baseline, demo pubblica o sistemi operativi esistenti.

## Precondizioni
- Pull request revisionata; CI, Rust lockfile, UI e sicurezza verificati.
- Policy 0.2.1 approvata dal titolare, inclusi significato del gate safety, fonti ed evidenze.
- Directory nuova e scrivibile, nessun accesso di rete al server locale, nessun database preesistente.
- Python 3.10+; ricompilare da sorgente se l'artefatto CI non è compatibile con il sistema.
- Non usare dati personali o casi ad alto impatto; nessuna automazione di decisioni o esecuzione.

## Artefatto CI Linux
Estrarre in una directory nuova, verificare `sha256sum -c SHA256SUMS` dalla radice.
Non sostituire i file dell'installazione esistente. `cd operational && bash avvia.sh`.
L'artefatto è un candidato con binario Linux x86_64, non una release certificata.
Aprire `http://127.0.0.1:8766/`. Se il binario è incompatibile, non aggirare il gate:
installare la toolchain ufficiale autorizzata e usare `bash collauda.sh`.

## Test di accettazione (sintetici)
| Prova | Risultato atteso |
|---|---|
| Carica esempio, valuta | B, circa 0.86; verifica Rust MATCHED |
| B safety FAIL | A; B esclusa senza score |
| A safety UNKNOWN, B FAIL | ASTENSIONE; nessun vincitore |
| Punteggi in parità, gate PASS | ASTENSIONE per parità |
| Rischio B >0.7, gate PASS | APPROVAZIONE_UMANA_RICHIESTA; execution_authorized=false |
| Rust indisponibile o divergente | errore; nessuna raccomandazione né nuovo evento |
| Verifica audit | testa corrispondente; conteggio coerente con esiti emessi |

Registrare data, commit, versione Python, binario e hash, pass/fail, anomalie e revisore.
Conservare la testa dell'audit in un luogo esterno fidato. Non sovrascrivere l'archivio
originale né condividere l'audit con dati reali. Congelare o revocare il pilot se una prova fallisce.

## Rollback
Arrestare il server con Ctrl+C. Conservare separatamente il database del pilot e la sua
testa verificata, senza riutilizzarlo come database di una versione diversa. Riaprire
solo la precedente versione conosciuta in caso di regressione; non aggirare i gate.
Prima di qualunque uso oltre il pilot è necessaria revisione umana di policy, rischi,
autenticità delle attestazioni, protezione dei dati e sicurezza delle dipendenze.
