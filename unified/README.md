# PENSAI UNIFICATO 1.0 — pilot locale consolidato

Consolidamento di Studio, Connect, Hub 0.2.2, Hardening, TRA 1.1, SAPIENS 1.1, LOGOS 1.0, LOGOS STS 1.1, GOVERNANCE 1.0, NAVIGATOR 1.0. Motore RC4 immutato al commit b0a36cf064c6aa9053db14c8f15e8e5838156aaa. Baseline Navigator 3a7070f8401ba0f6e88f70ae7b764e8c458e6e96 e TRA a56f8b2a38a1256a939284886eb24e03688daa5d, entrambi preservati.

**Pilot sintetico locale, non rilascio certificato di produzione.** TRA è il solo profilo facoltativo che prepara il caso con vincoli dichiarati e può declassare gate, mai generarne di positivi; il suggerimento economico non modifica Via Unica. SAPIENS, LOGOS, STS, GOVERNANCE e NAVIGATOR sono consultivi; nessuna fonte o scheda è verificata dal motore, nessun apprendimento né autorizzazione automatica. Il patrimonio originale non è incluso: indici e dossier vanno creati localmente su proprie copie autorizzate. Governance resta NOT_DETERMINED; nessuna classificazione normativa, certificazione, affidabilità linguistica o fattuale implicita.

## Installazione reversibile (solo Linux, Python 3.11+)

Richiede l'installazione RC4 originale con tar congelato, backup UI originale, la UI Hub/Connect riconosciuta e servizio già attivo su 127.0.0.1. Usare l'artefatto CI del commit esatto dopo entrambe le pipeline verdi, confrontare il digest SHA-256 esterno prima di estrarre in una nuova directory privata. Il pacchetto contiene solo file necessari, niente binari, database o dati originali. Dalla radice estratta, come utente proprietario, **mai sudo**:

```sh
python3 unified/install.py --check
# Sospendere tutte le valutazioni, chiudere le altre schede, poi:
python3 unified/install.py --maintenance
# Ripristino se necessario (senza eliminare archivi o eventi):
python3 unified/install.py --maintenance --restore
```

Per root o porta diversa usare --root e --port. L'installer non avvia o arresta il servizio, non altera policy del sistema, non scrive nel motore tranne l'HTML di presentazione. Ricontrolla tar originale, inventario completo, file congelati e cache esatte, backup UI, health, hash HTTP e testa audit prima/dopo; in caso di fallimento dopo swap ripristina la UI precedente. Il lock coordina solo installatori: sospendere valutazioni e scritture concorrenti; non tenta di eliminare eventi. Una cache non riproducibile, file sconosciuto o permesso insufficiente blocca l'installazione. Sidecar privati in data/unified-1.0/tools; gli archivi precedenti restano separati. Tenere il pacchetto verificato per rollback.

Aprire direttamente http://127.0.0.1:8766/ e controllare il marchio UNIFICATO · 1.0 PILOT e RC4 online. Eseguire esclusivamente casi fittizi a basso rischio. Il test di installazione non inserisce eventi nel database attivo. Le CLI sono in data/unified-1.0/tools/{navigator,governance,logos_sts,logos,sapiens}. Le procedure di governance, README e fixture restano locali; non caricare dati personali o documenti non autorizzati.

## Traguardo e attività future

La release integra componenti tecnici; i 36 controlli governance non sono tutti soddisfatti, gli indici STS non sono installati automaticamente, i documenti non verificati restano tali, NAVIGATOR non ricerca l'intero web e non certifica la verità delle fonti. Le soglie TRA sono sperimentali. Gli audit Z.ai precedenti non coprono l'intera nuova composizione. Non promuovere a uso vincolante o produzione pubblica prima dei riesami umani, legali, privacy e sicurezza necessari. Nessun aggiornamento dello Space pubblico.

I collaudi CI combinano tutti i test originali, regressione Rust/Python, browser con UI unificata, confronto tra richieste e risultati RC4, installer con fixture isolate e smoke HTTPS reale separato. Non rappresentano un collaudo di installazione effettiva finché l'utente non esegue il preflight e l'applicazione sul proprio PC.
