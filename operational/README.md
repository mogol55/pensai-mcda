# PENSAI MCDA 0.2 RC5 — candidato di revisione del rischio residuo

**NO-GO per l'uso operativo non validato.** RC5 è un candidato separato dalla baseline RC4 congelata; non è compatibile automaticamente con Site Guardian, Studio, Connect e Hub.

- [Regola del rischio residuo e condizioni di migrazione](RISK_RESIDUAL_RC5.md)
- Rischio dichiarato: 0 < r ≤ 1 oppure null (ignoto). Gate obbligatorio `risk_minimization` non compensabile; il motore non certifica la minimizzazione.
La governance Python resta l'autorità formale; il motore Rust RC2 effettua la verifica indipendente
dello scoring. Il gate sicurezza è obbligatorio, non compensabile e non certifica la sicurezza reale.

- [Gate di rilascio, provenienza e avvio](RELEASE_GATE.md)
- [Procedura di pilot locale e rollback](RUNBOOK_PILOT.md)
- [Contratti JSON](contract/)
- [Demo CPU separata (candidato)](hf_demo/README.md)
- [Esempio fittizio](examples/acquisto.json)
- [Documentazione storica RC2](README_BASELINE_RC2.md)

Eseguire `bash collauda.sh`, poi `bash avvia.sh` esclusivamente su una macchina locale autorizzata.
Il launcher richiede Rust, l'API non è esposta in rete, l'audit ha un file dedicato. L'esito è una
proposta formale, mai un'autorizzazione, e la policy/evidenze devono essere valutate da esseri umani.

La modalità Python-only è disponibile per collaudo tecnico (`python -m pensai`), non per la
modalità integrata. Un errore di Rust, audit o disaccordo fra i motori blocca l'esito.
