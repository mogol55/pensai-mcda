# PENSAI CONSOLIDAMENTO 0.2.2 — audit and regression register

Candidate over Hub 0.2, base commit `d346c60d0a02f23fb4398099fb45f112e5ec2c22`.
Frozen RC4: `b0a36cf064c6aa9053db14c8f15e8e5838156aaa`.
Reference: Z.ai independent audit of PR #4, commit `d121ec991c0d7fa24849278aaf16d7b4a6b849ef`, 30 December 2026.
No change to the RC4 engine, schemas, Rust, audit DB, or Studio baseline.
The candidate is not an independent certification and does not authorize actions.

## Traceability of findings

| Finding | Change in candidate | Reproduction / remaining boundary |
|---|---|---|
| 4.1 JSON recursion | Bound JSON length and depth before parsing in both archive CLIs and JS adapters; handle RecursionError | test_deep_json_cli_no_traceback_no_database; deep JSON probe |
| 4.2 Validation mismatch | Strict Gregorian seconds and explicit offset; fractional precision 1–6, exact RC4 algorithm version; UUID/hash length | Shared timestamps.json and JS/Python tests; no implicit next-version migration |
| 4.3 Unicode bidi | Reject bidi controls in import text/keys, RISOLVO/Browser visible text, Hub names and titles | test_adapters; ordinary RTL letters remain accepted. Manual user-entered text is outside this import guard |
| 4.4 Quadratic journal | One full validation per committed append inside BEGIN IMMEDIATE; check schema excludes triggers/extra objects; validate new payload before insert | test_append_scans_once_and_validates; still O(n) per append, O(n²) over n successive events; local pilot only |
| 4.5 Coherent rewrite | Optional independent prefix checkpoint. Verify checkpoint head at checkpoint sequence; reject truncation or changed prefix; no silent overwrite | test_external_anchor_rewrite_truncation_and_growth. Not a signature and protects only anchored prefix; if attacker can replace both DB and anchor, no authenticity guarantee |
| 4.6 Privilege and live swap | One user-owned, non-elevating installer; explicit maintenance acknowledgement; initial read-only check; lock among installers, verified backup, atomic UI replace, before/after health + same audit and exact HTTP UI hash; rollback on failure | Installer tests; no engine-side lock, cannot prevent a concurrent valuation; operator must suspend valuations. Sidecars/backup may remain after abort; no journal deletion |
| 4.7 Extra files | Pinned release tar hash and manifest; enumerate operational inventory; reject unknown files, dirs and symlinks; only exact reproducible runtime bytecode accepted | test_exact_inventory_extra_file_dir_symlink_and_tamper, test_cache_exact_only. Stale/relocated caches halt installation instead of silently being removed |
| 4.8 CI post-merge | The unified workflow runs on PR and push to integration destinations and hardening branches | Actions logs and workflow source; candidate also builds and tests both overlays |
| 4.9 Reproducibility | Public synthetic probes, shared fixtures, immutable source pins, build comparison, Rust 1.85 locked, RC4 and browser integration via CI; package only after green | Re-run commands below and inspect exact candidate run. Historical native sources and Z.ai's original scripts are not distributed here; prior native results remain historical claims, not independently revalidated by this repo |

## Reproduce

From repository root, checkout the exact reviewed candidate commit (not a moving branch):

```bash
git diff --exit-code b0a36cf064c6aa9053db14c8f15e8e5838156aaa HEAD -- operational
git diff --exit-code d346c60d0a02f23fb4398099fb45f112e5ec2c22 HEAD -- studio
(cd operational/rust_rc2 && sha256sum -c MANIFEST.sha256)
python3 connect/build_ui.py studio/ui.html /tmp/connect-ui.html
cmp connect/ui.html /tmp/connect-ui.html
python3 hub/build_ui.py /tmp/connect-ui.html /tmp/hub-ui.html
cmp hub/ui.html /tmp/hub-ui.html
python3 hardening/pin.py --check
node --test connect/test_connect.cjs hub/test_hub.cjs hardening/test_adapters.cjs
python3 -m unittest discover -s connect -p test_archive.py -v
python3 -m unittest discover -s hub -p test_history.py -v
python3 -m unittest discover -s hardening -p 'test_*.py' -v
```

CI contains the precise Rust, RC4 Python and Chromium commands, plus packaging.
Installer tests construct a synthetic tar and substitute its hash for the fixture;
they test inventory, permission boundary, rollback and HTTP without touching a live
PENSAI deployment. Production installer accepts only the pinned RC4 release tar.
No source, private memory, API key, original audit database or case data are published.

## Candidate local use — after review

Download the CI package, verify its provenance against the reviewed commit/running
CI and check SHA256SUMS before running. Extract into a user-owned private directory.
Never run installer with sudo; if an external staging location requires elevated
read, copy the verified package separately, explicitly, as an administrative step.
Run from the extracted package root, as the normal PENSAI user:

```bash
python3 hardening/install.py --target hub --check
# After human approval and suspend other evaluations:
python3 hardening/install.py --target hub --maintenance
# Restore prior UI, preserving sidecars, archives and RC4 audit:
python3 hardening/install.py --target hub --maintenance --restore
```

Target connect is also supported. Default path is
`$HOME/TUTTO/001-PENSAI/PENSAI-RC4-operativo`; --root and --port override.
Installer stops on unexpected engine files, stale/mismatched caches, backup mismatch,
or failure of the local HTTP checks. For a cache mismatch inspect the file while
the server is stopped and quarantine only identified generated caches separately;
never remove engine content or the archive. No installer writing to operational/
other than the UI replacement; all staging/sidecars under data/hardening-0.2.2.
Do not start evaluations during maintenance. The installer lock only coordinates
installers, not direct HTTP requests. Restore requires the corresponding target
and the known prior UI. Installation is not performed automatically by CI.

Experience journal remains separate from RC4 audit and legacy history. Use the
correct archive CLI and existing DB (no migration of application_id or schema):
```bash
A="$HOME/TUTTO/001-PENSAI/PENSAI-RC4-operativo/data/hardening-0.2.2/archive-hub.py"
DB="$HOME/.local/share/pensai-hub/experience.sqlite3"
python3 "$A" --db "$DB" verify
# after at least one valid event, on a separate trusted directory/device
python3 "$A" --db "$DB" checkpoint --out /trusted-separate-dir/head.json
python3 "$A" --db "$DB" --anchor /trusted-separate-dir/head.json verify
```
For subsequent import/feedback supply --anchor before the command to enforce the
same protected prefix. Preserve the checkpoint independently (prefer off-host or
read-only trusted storage); issue a new checkpoint after verifying the old one.
Without --anchor verification checks only internal consistency. These are hash
commitments, not signatures or authenticated external attestations. No claim that
hashing authenticates engine output or a human actor.

## Open boundaries for independent review

- No audit certification, production release, external server deployment or
  permission to act is implied. RC4 is the sole scoring/governance engine.
- URL filtering in imported dossiers remains syntactic; adapters do not fetch.
  Browser launcher has separate policy, and DNS/private redirects need additional
  operational controls; imported evidence is always unverified.
- PII heuristics are not anonymization; use synthetic low-risk cases only.
- Legacy components remain external and their historical test counts are not
  reproduced by this code alone. Ask the owner for authorized source copies and
  original test scripts if repeating historic native tests.
- Installer assumes a user-owned local installation, a quiet maintenance window,
  the original package, trusted interpreter and trusted host. A malicious host or
  concurrent non-cooperating local writer is outside these guarantees.


## Third audit and consolidation (0.2.2)

Independent audit #3 reviewed HUB 0.2 at d346c60 and HARDENING 0.2.1 at
1e2e631c04670c2b3c082c1b1d9908e77f65bf3a. Favorable, conditional on joint
consolidation; no high/critical findings reported. The previous seven Hub
findings are already corrected by Hardening. Three remaining minor findings:

| Finding | Consolidation correction | Reproduction |
|---|---|---|
| 3.8 Worker created_at | Shared strict timestamp contract | test_adapters.cjs: all 22 cases, recomputed entry hashes |
| 3.9 History captured_at | Shared strict timestamp contract | test_adapters.cjs: all 22 cases, recomputed envelope hashes |
| 3.10 History import confirmation | Explicit consent after validation, before replacing the summary | hub/test_hub_e2e.py: dismiss then accept; case not modified and zero POSTs |

Reject malformed timestamps even if hashes match; old nonconforming exports
must be regenerated by their source (no silent timestamp rewriting).
The consolidated UI and installer are versioned 0.2.2; RC4 stays 0.2.0rc4.
The installer also stops if inventory traversal encounters a filesystem error.
No legacy DB migration, no public deployment of the historical services.
The third audit covers the previous exact candidate, not these new changes;
regression CI verifies this patch, not a fourth independent audit.
