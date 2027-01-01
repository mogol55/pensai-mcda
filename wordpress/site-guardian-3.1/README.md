# PENSAI Ecosystem Registry 1.0 — Site Guardian 3.1.0

Estensione documentale integrata nel plugin WordPress esistente per pensai.eu; nessun motore MCDA duplicato. Copia versionata di 18 schede, riferimenti GitHub osservati il 1 gennaio 2027, identificati da SHA Git completi. Il registro descrive gli stati dichiarati e distingue candidati, piloti e gate aperti/bloccati/non attestati. I link PR/issue sono rimandi a discussioni modificabili, non attestazioni. I commit identificano contenuto, non efficacia; la fotografia non è in tempo reale. Le schede non rappresentano l'intero inventario di rami o repository.

- [Pacchetto ZIP](PENSAI-Site-Guardian-3.1.0.zip), installabile sostituendo la 3.0.0 **senza disinstallarla**.
- [Manifesto pubblico](pensai-link-guard/inc/ecosystem-registry.json), [SHA-256 pacchetto e sorgenti](SHA256SUMS).
- [Riferimento congelato precedente e plugin 3.0.0](../site-guardian/): conservati immutati. Il riferimento locale WordPress non viene sostituito.
- [Motore RC4 immutabile](https://github.com/mogol55/pensai-mcda/tree/b0a36cf064c6aa9053db14c8f15e8e5838156aaa/operational).

## Installazione governata

1. Conservare il backup completo file/database e l'esportazione amministrativa del riferimento 3.0 in privato. Verificare che il riferimento attivo coincida ancora con il digest comunicato; eseguire il collaudo su staging isolato quando disponibile.
2. Caricare il nuovo ZIP e sostituire la versione installata (stessa directory e file principale). Non disinstallare né svuotare i registri. La sostituzione è un cambiamento intenzionale: non può conservare lo stesso SHA-256 attuale perché versione e file Guardian sono inventariati. Non alterare la baseline per eludere il delta.
3. Controllare i 20 requisiti del Site Freeze e il confronto con la baseline attiva: verificare esclusivamente le variazioni attese in settings e plugins; gli altri ambiti non devono cambiare per il solo aggiornamento. Conservare l'esportazione privata.
4. Strumenti > PENSAI Ecosystem Registry (o pulsante in Site Guardian) → anteprima in sola lettura. Nessuna pagina o menu creati in automatico. Se il manifesto è alterato, il rendering è sospeso e la diagnosi antiregressione incompleta.
5. Se l'anteprima è corretta e si approva l'intervento editoriale, aggiungere manualmente una pagina con il blocco Shortcode `[pensai_ecosystem_registry]`. Verificare pubblicamente il rendering e i link; il confronto rileverà la pagina/il menu modificati. Non promuovere un riferimento parziale o senza evidenze.
6. Esportare un caso antiregressione e valutarlo con RC4 originale; importare Decision Record nativo con audit verificato, registrare revisione umana e post-check del digest finale. Solo allora un nuovo riferimento può diventare attivo; il precedente rimane nello storico.

Rollback: se necessario, sostituire con lo ZIP 3.0.0 originale, senza disinstallare. Il rollback del solo codice non annulla modifiche indipendenti a pagine, impostazioni o database; verificare il riferimento e usare backup/revisioni se necessario.

## Evoluzioni future
Aggiornare il manifesto in un nuovo commit e nuovo pacchetto con data, SHA Git completi e fonti pubbliche, verificando l'esattezza delle dichiarazioni. Il workflow esegue verifica offline ZIP/sorgenti, controllo invarianti 3.0, lint e test PHP sintetici. Nessun aggiornamento dal ramo mobile, token, richieste HTTP in WordPress, cron, scrittura sul DB o pubblicazione automatica; non si allegano report privati, corpus o export amministrativi. Il rischio residuo tende a zero, non è presunto nullo.

I test offline non sostituiscono il collaudo WordPress/staging, né verificano l'autenticità del manifesto o l'effettiva disponibilità del sito. Il modulo non decide né autorizza.
