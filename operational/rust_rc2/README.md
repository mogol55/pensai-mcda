# PENSAI MCDA 0.2 UNIFICATO — port Rust, proposta RC2

**STATO: sorgenti realizzati. Compilazione, test Rust e collaudo del browser da eseguire. Non è un rilascio operativo definitivo.**

Trasposizione in Rust del nucleo Python 0.2.0-RC1 fornito, con correzioni proposte per i rilievi del rapporto tecnico del 21 dicembre 2026. Non sostituisce né modifica il progetto Python. Il pacchetto non contiene i sorgenti della governance autentica del primo motore.

## 1. Avvio su Linux Mint

Prerequisiti: Rust stabile (versione 1.85 o successiva), Cargo, toolchain di compilazione Linux e connessione a crates.io per il primo ripristino delle dipendenze. Rust e Cargo si possono installare seguendo le istruzioni ufficiali su https://rustup.rs/. Non sono inclusi eseguibili precompilati.

Estrarre questo ZIP in una cartella scrivibile, aprire un terminale nella cartella estratta ed eseguire:

```bash
rustc --version
cargo --version
bash collauda.sh
```

Il comando esegue i test Rust, costruisce il binario release e, se Python 3 è disponibile, esegue il test HTTP locale (solo libreria standard Python). Allestimento iniziale di Cargo: le dipendenze dirette sono fissate in Cargo.toml, ma **Cargo.lock non è fornito** perché Cargo non era installato nell'ambiente di preparazione. Dopo la prima build riuscita, conservare Cargo.lock e rieseguire con `cargo test --locked` e `cargo build --release --locked`.

Per avviare l'interfaccia locale:
```bash
bash avvia.sh
```
Aprire manualmente **http://127.0.0.1:8765/** nel browser. Per arrestare: Ctrl+C. Non esporre il server sulla rete. Nessun sudo per l'uso del progetto.

### CLI
```bash
cargo run --release -- examples/acquisto.json
# oppure, una volta compilato:
./target/release/pensai-mcda examples/acquisto.json
# ingresso standard:
cat examples/acquisto.json | ./target/release/pensai-mcda -
```

Il caso atteso ha candidato diagnostico B con SAW circa 0,86 contro 0,84 di A. La risposta pubblica **deve** mantenere:
```json
{
  "decision_status": "abstention",
  "decision_reason": "original_governance_not_integrated",
  "recommendation": null,
  "authorization": false
}
```

La risposta completa include anche `diagnostic`. Codice di uscita 0 indica elaborazione, non approvazione; 2 indica errore d'input/uso. Errori CLI su stderr. API `POST /api/evaluate` con request JSON e Origin locale esatto.

## 2. Architettura

```text
JSON / UI locale / CLI
        |
        v
parser.rs  (UTF-8, max 1 MB, rifiuto duplicati)
        |
        v
policy.rs  (validazione semantica, policy, SHA-256)
        |
        v
scoring.rs (utilità assolute, SAW, TOPSIS, soglia/parità)
        |
        v
lib.rs: real_decision -> sempre astensione decisionale
```

La libreria fornisce:

- `evaluate(&[u8])`, `rank(&[u8])`, `robust_rank(&[u8])`: stesso calcolo puro, risultato diagnostico JSON.
- `real_decision(&[u8])`: facciata pubblica fail-closed.
- `evaluate_after_gates(&[u8], &[String])`: funzione interna per l'orchestratore autentico da integrare; accetta esclusivamente ID già ammessi da un chiamante fidato, non attesta che i gate siano stati eseguiti. Restituisce risultato e sintesi per audit, non autorizzazione.

Il Rust di questo progetto vieta blocchi unsafe con `#![forbid(unsafe_code)]`; ciò non costituisce una verifica di tutto il codice delle dipendenze. La facciata HTTP non espone admitted_ids. Gli schemi 0.2 sono copiati intatti dal pacchetto Python. Gli schemi descrivono forma e tipi; vincoli semantici ulteriori risiedono nella validazione.

## 3. Specifiche matematiche

Per ogni criterio j, H_j > L_j è una scala fissa. Utilità di beneficio: (x-L)/(H-L). Utilità di costo: (H-x)/(H-L). Gli ingressi numerici sono ordinariamente binary64.

SAW è l'unico punteggio. Ponendo s_j = w_j/max(w), il calcolo implementato è:

```text
S = sum(s_j * u_j) / sum(s_j)
p_j = s_j / sum(s_j)
```

Le somme usano compensazione di Neumaier in ordine canonico. È l'equivalente matematico di sum(p_j*u_j), con diversa traiettoria di arrotondamento rispetto al Python RC1. I contributi esposti sono p_j*u_j. La loro somma può differire dallo score di pochi ulp.

Per TOPSIS sono usate distanze euclidee ponderate dall'anti-ideale fisso a 0 e dall'ideale fisso a 1: D-=hypot(p*u), D+=hypot(p*(1-u)), indice D-/(D-+D+). Non è un secondo decisore. L'uguaglianza degli insiemi al vertice entro 1e-9 misura solo concordanza metodologica.

La scala delle utilità usa BigRational per evitare overflow di H-L negli intermedi, poi torna binary64. La tolleranza 1e-9 si applica ai pareggi, non alla soglia minima. In assenza di alternative, con valori null negli ammessi (anche peso zero), score sotto soglia oppure parità al vertice, nessun candidato unico. I dati sono validati prima del filtro. Il gruppo di pari merito è riferito al massimo, non calcolato a catena.

## 4. Correzioni proposte rispetto alla RC1

| Rilievo del rapporto | Intervento |
|---|---|
| F02: score perfetto sotto soglia 1 per arrotondamento | SAW come rapporto tra due somme compensate delle coordinate scalate. Con utilità tutte perfette, numeratore e denominatore sono identici e il rapporto è 1. Non viene introdotta una tolleranza per abbassare la soglia. Test di regressione dedicato. |
| F04: perdita di precisione negli interi | I letterali JSON interi la cui conversione binary64 perde precisione sono respinti con unsafe_integer. La UI verifica anche il testo intero prima di convertirlo. I letterali decimali/scientifici conservano la semantica binary64; non è garanzia di aritmetica decimale esatta. |
| F06: output UI obsoleto | Invalidazione su modifica o aggiunta/rimozione/esempio; risposta mostrata soltanto se corrisponde alla generazione corrente. Da verificare in browser. |
| F07: tipo errato del filtro interno | API Rust con slice tipizzata di String; duplicati e ID ignoti respinti, assenza del parametro non rappresentabile nella firma. |
| F01/F03/F05: governance, autenticità di policy, audit | Bloccanti aperti: non sono stati implementati sostituti. La facciata resta non autorizzativa. |

### Compatibilità e differenze deliberate

- Identificatore di protocollo invariato: `pensai-mcda-0.2`. Versione software Rust proposta: `0.2.0-rc.2`.
- I valori sono finiti binary64; per gli interi letterali non esattamente rappresentabili il Rust è deliberatamente più restrittivo. Con numeri decimali o espressi in notazione scientifica può sussistere la perdita di precisione documentata in RC1. Se serve esattezza assoluta, occorre un contratto decimale/razionale versionato.
- Errori di sintassi Unicode (es. surrogate isolato) possono essere `invalid_json` invece di `invalid_utf8`. Profondità JSON limitata a 64, oltre ai limiti originali. I codici pubblici non contengono i valori inseriti.
- L'hash SHA-256 usa policy ordinata e una rappresentazione dei float in stile Python (esponenti canonici, .0 per interi float, UTF-8). Sono inclusi vettori con digest attesi del Python. La parità byte-per-byte, soprattutto per casi float estremi, **non è attestata** finché i test non sono superati sul toolchain scelto.
- Le somme e hypot possono differire a livello di ulp; per lo score non si arrotonda a decimali prima del confronto. Verificare anche i casi prossimi a soglia o parità. Non assumere compatibilità bit-a-bit.
- La semantica dei pesi e del punteggio è mantenuta; entrambi i percorsi rank e robust_rank riusano lo stesso nucleo. Non è compatibile con le vecchie API 0.1 con scale relative.

## 5. Sicurezza e governance

HTTP ascolta solo 127.0.0.1; verifica Host, Origin, MIME, Content-Length e rifiuta richieste troppo grandi o Transfer-Encoding. Usa no-store, CSP, protezioni frame e no-sniff. Non persiste dati e non registra le richieste in applicazione. È un server di sviluppo senza autenticazione, senza isolamento multiprocesso e senza garanzie di disponibilità; eventuali limiti di timeout, concorrenza e risorse vanno collaudati prima di ogni uso oltre la diagnostica locale. Nessuna azione è eseguita.

Recuperare i sei sorgenti originali: core.py, service.py, audit.py, http.py, __main__.py, __init__.py. Verificare provenienza, API e dipendenze. La policy di calcolo pubblica non è una policy approvata. Occorre il titolare della policy, uno snapshot immutabile e il legame dei gate con la stessa richiesta. Conservare rischio, approvazione umana e audit autentici. L'hash identifica solo la policy di calcolo, non è firma/anonimizzazione. La proiezione audit_summary non è un audit persistente.

## 6. Collaudo e provenienza

Archivio Python sorgente: PENSAI_MCDA_0.2_UNIFICATO_RC1(1).zip  
SHA-256: 98c939c789f477db0cac01fda6555680ef59eda12437ede7866cd63e46f99c6b

- `tests/cases.json`: 18 vettori originali ripresi senza modifiche, da eseguire con entrambe le facciate.
- `tests/python_reference.json`: 34 scenari; output realmente calcolati dal Python RC1, inclusi digest, SAW e TOPSIS. Vedi generazione in `tests/generate_python_reference.py`. Non sono risultati dell'eseguibile Rust.
- `tests/conformance.rs`: test originali, confronto con Python (tolleranza 5e-14 per punteggi), regressioni e test CLI.
- `tests/http_smoke.py`: collaudo opzionale della UI servita via HTTP, parità CLI, origine, Host, MIME ed errori.
- `COLLAUDO.txt`: stato esplicito delle verifiche effettivamente svolte.
- `MANIFEST.sha256`: impronte di tutti i file del pacchetto (escluso il manifesto stesso).

GO diagnostico solo dopo build e suite superate. GO decisionale richiede in aggiunta governance autentica integrata e collaudata, audit verificato, approvazione del titolare, test di regressione e validazione della UI. **Non è ancora un prodotto operativo certificato.**
