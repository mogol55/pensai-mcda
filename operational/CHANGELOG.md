# Changelog

## 0.2.0rc5 — candidato, 2027-01-01
- Foundation 0.2, governance 0.2.2: rischio residuo non nullo e gate obbligatorio `risk_minimization`.
- Contratti governati, UI locale e test aggiornati; scoring Python e Rust RC2 invariati.
- Audit predefinito separato; nessuna migrazione o distribuzione automatica. RC4 congelato resta operativo nel proprio ambiente sperimentale.

## 0.2.0-rc2 — 2026-12-21
- Conservati i sei sorgenti Foundation 0.1 originali, verificati tramite SHA-256.
- Integrati gate ed evidence_gate originali, trigger di revisione umana e audit a catena.
- Unico calcolo 0.2 SAW/TOPSIS diagnostico; nessun fallback relativo né vincitore in parità.
- Nuovo contratto governato; UI, CLI e API convergono sul servizio auditato.
- Audit aggiunge versione, soglia e hash di policy, codici esito e metadati strutturati; fail-closed.
- Severità e limiti documentati, 90 test automatici superati.

## 0.2.0-rc1 — 2026-12-21
- Nucleo puro a riferimenti fissi, validazione, concordanza e test comuni.
- UI diagnostica senza autorità decisionale e senza audit; 48 test superati su Linux Mint.

## 0.2.0rc3 — candidato
- Ripristino della baseline verificata; governance 0.2.1: gate safety esplicito, non compensabile.
- Bridge fail-closed con Rust RC2 (senza porting delle regole Python), metadato e tracciamento del confronto.
- Cargo.lock generato tramite runner GitHub, CI e test browser sui casi di sicurezza.
- Demo sintetica CPU separata, non ancora distribuita.
