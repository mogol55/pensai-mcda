# PENSAI LOGOS 1.0 — laboratorio sperimentale

Base: SAPIENS 1.1 validation, commit f09f2b9326c80219ff16f419238b6f9230486d1e. RC4, Studio, Connect, Hub, Hardening e SAPIENS originali restano immutati. Questa variante HTML è consultiva; non è un installer e non viene distribuita sul servizio attivo.

## Audit del patrimonio
- 7 copie identiche del dizionario terminologico IT/EN 0.9.0, 101 codici PEN-0001…PEN-0101 e 101 identificatori coerenti con TERM_CODE_LOCK. I due documenti hanno superato la validazione Draft 2020-12 con gli schemi originali. Le quattro impronte SHA-256 e i conteggi sono nel catalogo.
- 101 definizioni IT e 101 EN lette e confrontate per plausibilità contestuale. Non si tratta di certificazione traduttiva o verifica indipendente delle fonti. 101/101 sono ancora IN_REVIEW; 33 mancano di note bilingui. Dieci osservazioni mirate sono state aggiunte senza cambiare codici, etichette o stato.
- Fonti storiche dichiarate: Crusca, Oxford BNC, Cambridge, Treccani, Parlamento UE; lo storico dichiara completato un controllo istituzionale per PEN-0101. La consultazione primaria attuale non è stata verificata in questa fase.
- 57 collegamenti editoriali proposti, con direzione esplicita, senza transitività o fusione automatica; le etichette IT/EN condividono l'ID originale. Dieci etichette ES sono proposte sperimentali originali, non un'approvazione linguistica; non sono equivalenze accertate.
- LESSICO_BASE_IT_EN.json (57 voci) e vocabulary.json (15 voci) sono fonti distinte censite. Non sono stati fusi con i 101 ID: occorre una mappatura con provenienza e controllo di licenza. Non si pubblicano definizioni originali, contenuti privati o corpus massivi.

## Recupero locale del lessico storico
L'HTML 120_dizionario-pensai.html, SHA-256 53a194faff7457e262287d3b49c51642d7b68617ad1aa53f9d7a035b5a61805f, contiene due letterali JSON con forme. Il vecchio split cercava un vero carattere di fine riga mentre i separatori sono sequenze letterali backslash+n.
Il parser legge i dati senza eseguire JavaScript. Prova in sola lettura sul file originale: 60.700 forme uniche normalizzate, 60.660 forme importabili, 40 escluse dal filtro tecnico (caratteri o lunghezza); non sono definizioni o traduzioni. Il numero storico dichiarato 935.807 non è stato riconciliato con un corpus disponibile. Non si presume che le forme siano corrette, prive di nomi personali o appartenenti a una determinata lingua. Non ridistribuire il corpus prima della verifica dei diritti.
Per ricreare **sul proprio dispositivo**, senza modificare la sorgente:
```bash
python3 logos/recover.py "/percorso/120_dizionario-pensai.html"
python3 logos/recover.py "/percorso/120_dizionario-pensai.html" --output "$HOME/logos-lessico-locale.json"
```
Il secondo comando crea esclusivamente un nuovo file modo 0600; non sovrascrive. Importare nella variante Studio LOGOS. L'impronta presente nel JSON importato è una dichiarazione, non attestazione del browser. La ricerca delle forme è esatta e restituisce FORMA_PRESENTE_NON_VALIDATA o NON_SO; nessun significato è dedotto. Il pacchetto non viene salvato automaticamente o trasmesso e viene azzerato al nuovo caso. Non caricare dati personali. Nessun materiale massivo è incluso nel repository.

## Collaudi
```bash
python3 logos/build_ui.py sapiens/ui.html /tmp/logos-ui.html
cmp logos/ui.html /tmp/logos-ui.html
node --test logos/test_logos.cjs
python3 -m unittest discover -s logos -p test_recover.py -v
```
CI ripete controlli delle versioni congelate, Rust e Python RC4 e prove browser. La prova LOGOS controlla ricerche, import locale, rifiuto campi estranei, reset, equivalenza byte per byte delle richieste con e senza consultazione ed esiti selezionati uguali, nessun accesso esterno.
Nessuna integrazione in main o modifica del PC attivo. Prima di promuovere LOGOS: verifica fonti individuali, licenze, note mancanti, disambiguazione, revisione umana IT/EN ed ES. Nessun output LOGOS può modificare pesi, criteri, attestazioni, punteggi, gate, audit o decisioni RC4.
