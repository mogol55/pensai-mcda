# PENSAI — Regola fondativa del rischio residuo

**Proposta 2027-01-01.** Revisione umana e integrazione di versione richieste prima
dell'adozione operativa. La regola non modifica retroattivamente RC4,
i Decision Record precedenti o il loro audit.

## Principio

> Il rischio deve tendere a zero, mai essere dichiarato uguale a zero.
> La sicurezza perfetta non è contemplata: ogni decisione deve conservare consapevolezza
> dell'incertezza e di un possibile rischio residuo.

Per un rischio residuo dichiarato su scala normalizzata si usa:

\[
0 < r \le 1,\qquad r \to 0^+ \text{ come obiettivo di mitigazione.}
\]

Questa è una regola di prudenza del modello, non una legge scientifica secondo cui
ogni evento immaginabile abbia probabilità positiva. `risk_level` indica una stima
dichiarata su scala di valutazione, non una probabilità calibrata. Nulla consente
di garantire che un valore piccolo corrisponda al rischio reale.

## Condizioni formali proposte

1. **Rischio positivo:** ogni stima conosciuta di `risk_level` deve essere strettamente
   maggiore di 0 e non superiore a 1. Anche 0.0 e -0.0 sono rifiutati.
2. **Ignoto non è zero:** se il rischio residuo non è valutabile, usare `null`.
   L'alternativa non è ammissibile; se nessuna alternativa supera i gate, astensione.
3. **Minimizzazione non compensabile:** prima del calcolo, il nuovo gate
   `risk_minimization` deve essere dichiarato `PASS` e sottoposto a revisione
   con le evidenze. FAIL o UNKNOWN escludono l'alternativa, anche con punteggio
   perfetto. Un campo mancante è input invalido. Il gate sicurezza preesistente
   rimane separato e obbligatorio.
4. **Rischio residuo giustificato:** per dichiarare PASS, documentare i rischi
   individuati, le mitigazioni ragionevolmente praticabili e il rischio residuo,
   includendo se pertinente l'opzione di non intervento. Verificare che non sia
   ragionevole una mitigazione ulteriore o un'alternativa comparabile più sicura.
   Se il confronto è incerto, non dichiarare PASS. Nessuna epsilon arbitraria,
   arrotondamento a zero o riduzione artificiale del valore per ottenere un esito.
5. **Responsabilità:** la revisione umana valuta le evidenze dichiarate; il motore
   non certifica identità, sicurezza o adeguatezza delle mitigazioni e non autorizza
   azioni. La soglia fondativa di revisione per `risk_level > 0.7` resta invariata,
   come gli altri trigger esistenti. Valori inferiori non autorizzano azioni.
6. **Revisione continua:** nuove evidenze, mitigazioni, alternative comparabili,
   incidenti o divergenze tra stime ed esiti riaprono il caso.

Non si impone un limite numerico universale diverso dalla policy storica: un
livello adeguato dipende dal contesto, dalle evidenze e dal gate sicurezza. Non si
sceglie automaticamente l'opzione con valore numerico più piccolo, né si usa il
rischio come spareggio per forzare una Via Unica. I criteri MCDA restano distinti
dai vincoli non compensabili.

## Esiti attesi

| Input o situazione | Comportamento |
|---|---|
| `risk_level = 0` | Input invalido, nessuna raccomandazione o evento decisionale |
| `risk_level = null` | Esclusione per rischio ignoto |
| `risk_minimization = FAIL / UNKNOWN` | Esclusione, indipendente dallo score e dalla stima |
| `risk_level = 0.01`, tutti i gate PASS | Possibile ammissibilità, non sicurezza certificata |
| `risk_level > 0.7`, alternativa selezionata | Approvazione umana richiesta secondo soglia storica |
| Nessuna opzione ammessa | ASTENSIONE |

## Implementazione candidata

Il candidato RC5 propone Foundation 0.2 / governance 0.2.2 /
software 0.2.0rc5. L'identificatore PENSAI_RISOLVO_2.1 e il contratto puro
di scoring pensai-mcda-0.2 restano invariati. Il digest di governance cambia
con le regole e i gate; il nucleo matematico Python e la verifica Rust RC2 non
sono duplicati né modificati. La verifica Rust riguarda lo scoring, non le
attestazioni di rischio.

Il candidato non è un rilascio, non sostituisce la versione congelata di RC4 e
non autorizza il passaggio operativo. Prima della migrazione devono essere
revisionati i contratti, gli adattatori, Site Guardian e le altre componenti
che accettano solo RC4, con test e approvazione umana. Conservare integralmente
gli archivi, i registri e gli esiti RC4.
