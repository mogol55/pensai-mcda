# PENSAI MCDA — candidato RC5 (non distribuire)

**Branch di sviluppo isolato.** Regola fondativa proposta: [rischio residuo](governance/RISK-RESIDUAL.md). [Specifiche e limiti del candidato](operational/RISK_RESIDUAL_RC5.md).

RC4 congelato e consolidamento 0.2.2 restano sul ramo main. Studio, Connect, Hub, Hardening e Site Guardian NON sono migrati a RC5 e non devono essere eseguiti come insieme con questo candidato. Le sezioni seguenti documentano la baseline di partenza.

---

# PENSAI MCDA

## PENSAI 0.2.2 — ecosistema consolidato su RC4

Il ramo di consolidamento integra **Studio, Connect, Hub e Hardening** sopra il motore **0.2.0rc4**, congelato al commit `b0a36cf064c6aa9053db14c8f15e8e5838156aaa`. RC4 rimane l'unico motore di supporto decisionale. Non autorizza azioni.

- [Hub 0.2.2 e componenti supportati](hub/README.md)
- [Connect](connect/README.md)
- [Registro di audit, regressione e installazione](hardening/AUDIT-REGISTER.md)
- [Workflow di verifica e pacchetto](.github/workflows/hub-ci.yml)

Tre audit indipendenti hanno dato parere favorevole sui commit precedenti; il terzo richiede il consolidamento congiunto di Hub e Hardening. Le tre osservazioni minori residue sono affrontate nel candidato 0.2.2 e coperte da regressioni. Nessuna certificazione assoluta di sicurezza o equivalenza dei componenti storici. RC4 locale, dati sintetici e revisione umana; servizi storici non pubblicati e nessuna migrazione automatica dei database.

Per l'installazione utilizzare il pacchetto prodotto dalla CI verde del commit consolidato, verificando SHA256SUMS e provenienza. Il comando `python3 hardening/install.py --target hub --check` effettua il preflight in sola lettura (richiede RC4 attivo); l'installazione richiede conferma esplicita di manutenzione e viene eseguita dall'utente normale. Nessun aggiornamento automatico del PC o della demo pubblica.

---

## Baseline storica e provenienza

PENSAI MCDA è un sistema di supporto decisionale multicriterio con governance, criteri misurabili, controllo umano e registro verificabile.

## Contenuto

Il file `PENSAI_MCDA_0.2_HANDOFF_COMPLETO.zip` contiene:

- governance Python;
- motore Rust RC2;
- contratti JSON;
- test e fixture;
- esempi;
- documentazione tecnica;
- manifest di integrità.

## Stato

Il pacchetto è una baseline tecnica avanzata. Prima di un uso operativo devono essere completati il collaudo locale Rust, la verifica della governance, il test della UI e la revisione umana della policy.

Il motore può restituire una raccomandazione provvisoria o un’astensione. Non autorizza esecuzioni automatiche e non sostituisce la responsabilità umana.

## Principi

- vincoli conformi, non conformi o ignoti;
- violazioni non compensabili dal punteggio;
- gestione esplicita dell’incertezza;
- non intervento valutabile;
- pesi e criteri documentati;
- audit e rollback;
- nessuna decisione automatica ad alto impatto.

## Provenienza

Il pacchetto è distribuito con manifest SHA-256. Verificare sempre l’integrità dell’archivio prima dell’uso.

## Licenza

Il progetto usa la **PENSAI Attribution License 1.0**. Consultare `LICENSE` per le condizioni di utilizzo e attribuzione.


## Candidato RC3 operativo (branch separata)

Il percorso [operational/](operational/) contiene la baseline Python recuperata, i sorgenti
Rust RC2, la proposta di gate sicurezza e il servizio locale con verifica Python/Rust.
Vedi [gate di rilascio](operational/RELEASE_GATE.md). Il candidato non è una release certificata.
