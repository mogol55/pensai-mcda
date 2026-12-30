# PENSAI STUDIO 0.1 — interfaccia sperimentale guidata
Studio è un'interfaccia HTML autonoma (senza librerie, rete esterna, LLM o persistenza delle bozze) che usa esclusivamente gli endpoint già presenti in PENSAI MCDA 0.2 RC4. Il ramo non modifica alcun file di `operational/` rispetto al commit RC4 `b0a36cf064c6aa9053db14c8f15e8e5838156aaa`. Il motore Python, la governance, Rust, il lockfile e il contratto JSON rimangono identici.
 
Cinque fasi: problema in linguaggio naturale, criteri con pesi/scale/direzioni e soglia, alternative e valutazioni, gate/rischio/confidenza/evidenze dichiarate, revisione ed esito. Il sistema non inventa valutazioni, non promuove automaticamente gate e non autorizza azioni. L'esempio caricato è esplicitamente fittizio. Non inserire dati personali.
 
Per prova locale si crea una copia temporanea dell'installazione RC4, si sostituisce **solo** `operational/pensai_app/ui.html` con `studio/ui.html` e si avvia con binario RC4 verificato e un nuovo audit. `studio/test_studio.py` automatizza il collaudo nel browser e verifica che solo il file UI cambi nella copia.
 
Installazione sull'operatore: conservare il file UI originale e verificare integralmente il pacchetto congelato RC4 prima di applicare l'overlay; verificare di nuovo tutti i file del motore e l'integrità audit. Il servizio esistente serve l'HTML dal disco; non cambiare le autorizzazioni, le porte o il database. Ripristinare il file originale se necessario.
 
Pilot locale a basso rischio, non certificato. Non è una chat generativa; guida la compilazione step-by-step e usa input dichiarati dall'utente. Non pubblicare l'API sulla rete.

## Overlay verificabile e rollback
`install_studio.sh` è limitato all'installazione locale del pacchetto RC4 Linux x86_64 SHA-256 `2ec162ea03857bfa14815f7c5d3ce21f9aa6d13a76c47fc52090b74445dc31cd`. Verifica i file di RC4 rispetto al manifest estratto dal tar originale prima e dopo l'overlay, esclusa la sola UI, verifica il checksum Studio, conserva l'interfaccia classica in `data/rc4-ui-original.html`, controlla versione, titolo HTTP e audit invariato, ripristina automaticamente la UI precedente in caso di errore. L'audit non viene modificato dall'installazione. Avviare con `bash install_studio.sh`; per ripristinare, `bash install_studio.sh --restore`. La verifica completa del manifest RC4 segnalerà solo la UI come diversa finché Studio è attivo: è la sostituzione intenzionale, non una modifica del motore. Non è richiesto un riavvio del servizio. Salvare o chiudere eventuali bozze in corso prima di cambiare interfaccia.
