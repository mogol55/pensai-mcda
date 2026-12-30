# PENSAI SAPIENS 1.0 LAB — patrimonio consultivo

Ramo sperimentale indipendente da HUB 0.2.2 (main 7a7e50f29f4200343aff0fde56935d429333f426).
Non contiene il ramo TRA, non modifica RC4 (baseline b0a36cf064c6aa9053db14c8f15e8e5838156aaa), non installa, non esegue azioni, non apprende e non promuove alcuna fonte.
La UI è generata da Hub: la consultazione non modifica richiesta, policy, gate, evidenze, risultato, audit o schede esperienza. Nessuna chiamata a un LLM, rete aggiuntiva o persistenza. Solo casi sintetici.

## Ricognizione 2026-12-30
- 36 documenti con SHA-256 calcolato sul disco (originali non modificati). Il catalogo è una **sintesi redazionale nuova**, non una copia dei documenti. Le impronte riferiscono i byte delle fonti osservate, non la verità delle affermazioni.
- 4 varianti (22 copie) di COSTITUZIONE.md, 19 copie identiche di ENCICLOPEDIA.md, 19 copie identiche di lessico.json, 5 copie identiche del patrimonio sapienziale, 2 copie identiche dell'ontologia nella cartella Progetto PENSAI. Il riferimento costituzionale più diffuso dice che il testo autentico approvato è da acquisire; la bozza v0.1 e il registro separato di adozione interna non provano approvazione definitiva. Confronto di hash e intestazioni, non equivalenza normativa.
- La fonte canonica dell'Enciclopedia coincide con l'hash del registro d'importazione. Manifest storico: 2.230 record strutturalmente validi, 1.829 hash distinti, 2.230 percorsi distinti. Non si presume che i file esistano ancora o che i loro hash siano attuali. Il conteggio storico dell'audit (4.251 file, 2.231 testuali) non è lo stesso perimetro del manifest. Il progetto contiene 5.558 file complessivi, inclusi codice e artefatti; il candidato archivio trovato nel sottoalbero del motore contiene 66 file, non l'archivio integrale descritto nell'audit. Inventario per conteggi, non tassonomia completa di tutta l'unità.
- Il rapporto storico di pubblicazione segnala 78 file con pattern potenzialmente sensibili, 265 con indirizzi email e 207 con riferimenti a licenze. Sono candidati storici, non esiti di un nuovo audit segreti. **Gate di pubblicazione integrale BLOCCATO**. Nessun file grezzo, nome privato, manifesto originale, backup, libro, contenuto autobiografico, dati esperienziali o chiave è pubblicato.
- I testi sulle fonti esterne, coscienza artificiale, comportamento professionale, metodi decisionali, robustezza, premi, autoevoluzione e conformità sono riferimenti/proposte storiche; non fatti accertati o funzionalità operative. La Costituzione italiana e materiali editoriali restano archivi separati: nessuna interpretazione legale o duplicazione di opere.
- Tutte le categorie richieste sono rappresentate; **non è una validazione documentale integrale**. La validazione è di integrità, struttura, coerenza di stato e confini tecnici, non di verità, diritti, autenticità, completezza o conformità legale. Il catalogo richiede revisione editoriale del proprietario.

## Uso e ampliamento locale
1. Consultare solo una copia temporanea RC4 con la UI generata (nessun installer). Cercare riferimenti per testo e categoria. Se assenti, NON_SO: nessuna risposta inventata. Le schede presentano stato, limite e hash della fonte dichiarato.
2. Generare, su un percorso esplicitamente autorizzato, un inventario aggregato: `python3 sapiens/inventory.py "/percorso/archivio" > inventario.json`. È sola lettura dei metadati, salta symlink, cartelle nascoste, cache e cartelle escluse. Non legge contenuti e non certifica privacy, licenze o integrità. Conteggi parziali se elementi inaccessibili/esclusi; nessun percorso privato nell'output.
3. Per recuperare una scheda, il revisore seleziona il documento sul disco, verifica fonte, esattezza, versione, diritti, privacy e limiti. Calcola SHA-256 sui byte originali localmente; riporta una sintesi minimizzata, mai il documento intero, nello schema di esempio `fixture-local.json`. Dichiarazione e stato revisione sono **dichiarati**, non autenticati; l'impronta è dichiarata per l'import locale. Non usare dati personali: le euristiche non dimostrano anonimizzazione. Nessun contenuto è promosso come evidenza RC4. Nessuna sovrascrittura del catalogo, massimo 100 schede. Rifiuto di campi estranei e comuni pattern sensibili/attivi. La scheda dimostrativa usa un hash fittizio.
4. Importare inventario e/o schede solo dopo conferma esplicita nella UI. Rimangono nella pagina, revocabili o rimossi al cambio caso/rinnovo pagina. Non effettuano fetch, auto-attestazione, auto-approvazione, modifica del punteggio, apprendimento o esportazione. La UI non è un vault: non caricare dati privati o confidenziali.

## Riproduzione e promozione
```bash
git diff --exit-code b0a36cf064c6aa9053db14c8f15e8e5838156aaa HEAD -- operational
git diff --exit-code 7a7e50f29f4200343aff0fde56935d429333f426 HEAD -- operational studio connect hub hardening
python sapiens/build_ui.py hub/ui.html /tmp/sapiens-ui.html
cmp sapiens/ui.html /tmp/sapiens-ui.html
node --test sapiens/test_sapiens.cjs
python -m unittest discover -s sapiens -p test_inventory.py -v
```
Il workflow verifica manifesto Rust, regressioni Python/JS/Rust, browser reale di Studio/Connect/Hub e SAPIENS, assenza di richieste esterne e identità dei POST RC4 con e senza schede locali. Artefatto solo laboratorio, nessun installatore.
Prima di promuovere: revisione costituzionale e dei conflitti, whitelist editoriale per ciascun contenuto, privacy/diritti, revisione indipendente dei casi e dei limiti del catalogo. Non fondere TRA o main senza approvazione.
