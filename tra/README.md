# PENSAI TRA — laboratory overlay 1.1 (experimental)

Based on user-supplied MCDA-TRA 1.0 RC3 prototype, integrated as a local,
optional profile in an independent generated HTML overlay on top of Hub
0.2.2. The consolidated deployment is not changed. The frozen engine remains
RC4 (b0a36cf064c6aa9053db14c8f15e8e5838156aaa). The experimental branch does
not install, merge or deploy. The lab artifact deliberately has no installer.

## Import and evaluate
Use synthetic cases only. The sample `fixture-tra.json` documents the strict
local input contract (2–20 alternatives), no case data stored automatically.
Open the TRA overlay **only in an isolated copy of the exact RC4 runtime**;
do not replace the live interface. The UI imports a profile after confirmation,
creates no PASS/evidence or risk/confidence, and requires explicit manual
declarations. Ordinary Studio/Connect/Hub behavior remains available in the
lab without TRA. Use low/medium priority only for TRA.

- Cost and budget in integer euro cents, null = unknown, common cost horizon.
- Resource review and free-option search are explicit declarations, not
  automated or verified research. Justify absence of usable free options,
  including when all free options fail/are unknown before scoring. A free
  option is never preferred against safety or eligibility.
- Fixed criteria E/S/A/C/U/T: 25/25/20/15/10/5; policy 1.0.0, minimum
  effectiveness .60, safety .80, accessibility >0, RC4 minimum score ≥.40.
  No caller overrides of floors or tolerance (.05). These are hypotheses
  for validation, not empirically calibrated.
- Cost-derived affordability follows TRA 1.0 formula. Missing monetary
  information stays unknown. Only gate downgrades at submission: safety and
  feasibility FAIL/UNKNOWN; never a new PASS. RC4 is the sole scorer, formal
  governance and audit; all RC4 gate and evidence requirements remain.
- The profile binds the original title/objective/deadline, exact alternatives,
  ratings, fixed policy and affordability. Reimport a corrected JSON if these
  change. Manual priority/ID, gate, evidence, risk, confidence and higher
  threshold are reviewable. The request boundary refuses incompatible edits.
- The procedure suggests a cheaper admissible option only beside a unique
  RC4 recommendation, within .05 score gap and minimum score, with no worse
  safety or risk and confidence ≥.40. It never changes Via Unica or executes.
  Cost savings are declared, not measured.

## Provenance and security boundary
TRA is implemented in a single JS module used by the browser and test harness;
the submitted Python RC3 prototype remains a historical reference, not a second
runtime. A one-shot local session captures the exact request body and immutable
context, obtains the actual response from the existing same-origin POST (no
new endpoint), checks RC4 version/Rust MATCHED/audit metadata, case, weights,
IDs, ratings, risk, confidence, declared gates and evidence consistency.
It rejects stale/mismatched responses and invalidates local advice on edits.
The optional separate receipt contains request/context/response SHA-256,
request ID/timestamp, audit head/sequence, statuses and non-authorization.
It excludes costs, raw case, criteria, evidence, option IDs and savings.
Receipt export checks the current RC4 audit head. Ordinary experience capsule
export is not offered for active TRA; no schema or database migration.
These are local hash commitments, not signatures or authenticated
attestations. RC4 does not return a signed request hash, and this binding
relies on the same-origin trusted local service and live session; a malicious
host or self-consistent forged receipt cannot be authenticated by hashing
alone. No raw case is persisted by TRA. Hashes of low-entropy inputs are not
anonymization. Do not share sensitive receipts.

## Audit response
- Unrelated request & mutable cost context: no importable result/context for
  advice, one-shot captured immutable snapshots and response checks; receipt
  binds exact bytes. Tamper probes and real browser receipt checks.
- Overridable thresholds: fixed versioned profile floors, tolerance, weights,
  explicit higher minimum score only.
- Free option present but infeasible: reason required at profile intake and
  again at submission if none appear formally eligible by declarations.
  RC4 alone determines actual eligibility/ranking.
- Search claims: explicit same-horizon, resources reviewed, zero-cost search
  done flags, not proof; no external fetch or auto-evidence.

## Reproduction
From checkout, not a live installation:
```bash
git diff --exit-code b0a36cf064c6aa9053db14c8f15e8e5838156aaa HEAD -- operational
git diff --exit-code 7a7e50f29f4200343aff0fde56935d429333f426 HEAD -- operational studio connect hub hardening
python3 tra/build_ui.py hub/ui.html /tmp/tra-ui.html
cmp tra/ui.html /tmp/tra-ui.html
PYTHONPATH="$PWD/operational" node --test tra/test_tra.cjs
```
The dedicated workflow repeats Rust locked tests, Python RC4, existing
integration suites and real browser E2E on temporary copies. Unit harness
uses real frozen Python core but adds synthetic service metadata (only the
real browser test checks actual Rust/audit). No real user data, paid service,
remote host or public deployment. Further validation of thresholds, cost
model, representative cases and human review is required before promotion.
