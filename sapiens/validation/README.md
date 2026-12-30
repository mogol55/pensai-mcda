# Validazione sistematica SAPIENS 1.1 — 2026-12-30
Secondo stadio sperimentale, separato da main e TRA. Il rapporto è **un'osservazione storica di integrità e triage**, non una certificazione o un'autorizzazione. Il motore RC4, Hub, Studio, archivi e dati sul PC restano invariati.

## Risultati realmente osservati
- Censimento in sola lettura: 29.658 file, 42.124.387.783 byte, 600 elementi/cartelle esclusi o non ispezionati; 13.361 candidati testuali, 1.511 formati office, 1.066 archivi, 13.720 altri.
- 13.323 testi letti entro 2 MiB per file (195.954.358 byte), SHA-256 calcolato: 6.694 impronte distinte, 6.629 copie identiche in eccesso. 38 testi oltre il limite; 16.297 file valutati solo come metadati. Chiavi o altri segreti non vengono esposti.
- 3.168 file in quarantena **logica**, non spostati: indicatori sovrapponibili, non prove di violazione. Fra gli indicatori: 705 email, 15 possibili identificativi, 75 possibili pattern segreti, 2.797 markup attivo, 52 codifica ignota; 654 riferimenti a diritti, 3.423 riferimenti a fonti. 10.155 testi senza indicatori bloccanti restano DA REVISIONARE, non approvati. Nessuna deduplicazione distruttiva.
- Manifest Enciclopedia: individuato un backup con 2.057 dei 2.230 record, tutti i 2.057 hash coincidono (55.045.124 byte letti); 173 mancanti. Non significa autenticità, completezza, licenza o verità.
- 36 fonti già catalogate: 36 hash corrispondenti; 37 ancore testuali riscontrate su 16 documenti. Le ancore sono stringhe mirate, non una verifica semantica integrale. Restano distinti status di bozza, proposta, riferimento interno e revisione.
- Cinque URL pubblici predefiniti del registro fonti (IEA, Ember, World Bank, WHO, NIST): richieste HEAD HTTPS con risposta 200, nessun link da testi privati seguito, nessun payload né affermazione esterna verificata. La connessione non dimostra l'autorevolezza di ogni contenuto o vigenza.
- Nella UI ogni scheda mostra la verifica documentale osservata, senza promuoverla a fatto. L'aggiunta non entra nella richiesta RC4, negli evidence gate, nel risultato o nell'audit. Nessun dato grezzo trasferito, nessuna pubblicazione integrale.

## Metodo ripetibile e confini
`scan.py` non esegue contenuti, non segue symlink, non apre archivi o formati office e non interroga URL; legge testo UTF-8 bounded, hash, controlli JSON (duplicati, nonfinite), pattern di rischio e riferimenti. Non è un anti-malware, un DLP o una garanzia di anonimizzazione; può avere falsi positivi e negativi. I formati non testuali e cartelle escluse si trattano con revisione separata. Il rilevamento di link non implica che siano validi. `--private-review-index` è opt-in, crea un nuovo file locale esclusivo 0600 fuori dall'archivio e contiene percorsi locali e hash: non pubblicarlo. Nessun indice privato creato durante il collaudo remoto, solo aggregati.
```bash
python3 sapiens/validation/scan.py "/percorso/archivio"
python3 sapiens/validation/verify_manifest.py "/percorso/manifest.json" "/percorso/backup"
python3 sapiens/validation/verify_sources.py sapiens/catalog.json "/percorso/mappa-privata.json" "/percorso/archivio"
```
Mappa privata: oggetto con chiavi uguali agli ID del catalogo, ogni valore con `path` relativo alla radice dichiarata e `anchors` (lista di brevi stringhe da verificare). Non inserire percorsi in GitHub. Solo metadati aggregati o esiti per ID noto.
La verifica fonti svolta a mano sul disco ha usato una mappa puntuale equivalente; il modulo riutilizzabile aggiunge guardrail e limiti. L'osservazione è una fotografia, non una firma o un proof of origin server-side.

## Gate editoriale prima della conoscenza validata nel merito
1. Identificare fonte primaria, versione, contesto, data, autore/autorità e licenza. 
2. Risolvere duplicati per hash senza cancellazione ed esaminare indipendenza delle fonti.
3. Bonificare i candidati bloccati localmente; per PDF/DOCX/ZIP usare una pipeline isolata e controlli dedicati, non aprire codice attivo.
4. Per ogni affermazione collegare evidenza concreta e fonte verificabile, classificare osservazione, interpretazione, ipotesi e incertezza; revisione umana esplicita, diritti e privacy.
5. Solo una sintesi minimizzata selezionata può entrare nel pack locale già definito da SAPIENS, come revisione dichiarata; nessuna auto-attestazione, modifica delle policy o dei pesi.
6. Nessun contenuto è promosso come verità automaticamente. Le 16 verifiche mirate confermano riferimenti documentali e provenienza, non le conclusioni nel mondo reale. I restanti 10.155 richiedono revisione e le altre categorie controlli dedicati. Pubblicazione archivio integrale resta bloccata.

## Test
`node --test sapiens/validation/test_review.cjs` e `python -m unittest discover -s sapiens/validation -p test_validation.py -v`.
La CI ripete anche regressioni RC4, integrità e browser reale, incluse identità dei POST RC4 con e senza consultazione. Nessuna installazione o merge autorizzati.
