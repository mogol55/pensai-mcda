"""Verifica incrociata locale: la governance Python resta l'autorità formale.

Il Rust RC2 riceve solo il sotto-contratto di scoring e alternative ammesse
dai gate autentici. Il suo output non può autorizzare né scegliere un'opzione.
Un errore, un timeout o una divergenza blocca il servizio prima dell'audit.
"""
import json
import math
import os
import subprocess
from pathlib import Path

class EngineVerificationError(RuntimeError):
    """Nessun esito emesso: verifica indipendente indisponibile o divergente."""


def _check(condition):
    if not condition:
        raise EngineVerificationError("RUST_VERIFICATION_FAILED")


def _number_close(a, b):
    return (type(a) in (float, int) and type(b) in (float, int)
            and math.isfinite(a) and math.isfinite(b)
            and math.isclose(a, b, rel_tol=0.0, abs_tol=1e-12))


def scoring_request(data, result):
    # Un rating ignoto dopo gate PASS deve raggiungere Rust e causare
    # astensione globale, mentre uno già escluso non deve bloccare gli altri.
    admitted = {o["id"] for o in result["options"]
                if all(v == "PASS" for v in o["gates"].values())
                and o["risk_level"] is not None and o["confidence"] is not None}
    return {"version": data["version"], "policy": data["policy"],
            "alternatives": [{"id": a["id"], "name": a["id"], "values": a["values"]}
                             for a in data["alternatives"] if a["id"] in admitted]}


def compare_diagnostics(python, rust, empty):
    _check(isinstance(rust, dict))
    for k in ("version", "policy_version", "policy_sha256", "status", "winner",
              "tied_ids", "topsis_top_ids", "concordance"):
        _check(k in rust and python[k] == rust[k])
    reason = "no_alternatives" if empty and python["reason"] == "no_admissible_alternatives" else python["reason"]
    _check(rust.get("reason") == reason and rust.get("governance") == "not_evaluated")
    _check(_number_close(python["minimum_score"], rust.get("minimum_score")))
    _check(isinstance(rust.get("ranking"), list))
    rows = rust["ranking"]
    _check(len(rows) == len(python["ranking"]))
    observed = {r["id"]: r for r in rows}
    _check(len(observed) == len(rows) and set(observed) == {r["id"] for r in python["ranking"]})
    for row in python["ranking"]:
        other = observed[row["id"]]
        for k in ("score", "topsis"):
            _check(_number_close(row[k], other.get(k)))
        details = other["details"]
        _check(isinstance(details, list) and len(details) == len(row["details"]))
        by_key = {d["criterion"]: d for d in details}
        _check(len(by_key) == len(details) and set(by_key) == {d["criterion"] for d in row["details"]})
        for d in row["details"]:
            for key in ("utility", "weight", "contribution"):
                _check(_number_close(d[key], by_key[d["criterion"]].get(key)))


def verify_rust(data, result):
    """Return MATCHED or NOT_REQUESTED; operational launcher requires MATCHED."""
    executable = os.environ.get("PENSAI_RUST_BIN")
    required = os.environ.get("PENSAI_REQUIRE_RUST", "0") == "1"
    if not executable:
        if required:
            raise EngineVerificationError("RUST_VERIFICATION_FAILED")
        return "NOT_REQUESTED"
    try:
        # Absolute deployment path; no shell, user-controlled command or fallback.
        binary = Path(executable)
        _check(binary.is_absolute() and binary.is_file())
        request = scoring_request(data, result)
        payload = json.dumps(request, ensure_ascii=False, allow_nan=False).encode("utf-8")
        completed = subprocess.run([str(binary), "-"], input=payload,
                                   capture_output=True, timeout=15, check=True)
        _check(len(completed.stdout) <= 8_000_000)
        envelope = json.loads(completed.stdout)
        _check(isinstance(envelope, dict) and envelope.get("authorization") is False
               and envelope.get("recommendation") is None
               and envelope.get("decision_status") == "abstention"
               and envelope.get("decision_reason") == "original_governance_not_integrated")
        compare_diagnostics(result["diagnostic"], envelope["diagnostic"], not request["alternatives"])
        return "MATCHED"
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, subprocess.SubprocessError) as exc:
        raise EngineVerificationError("RUST_VERIFICATION_FAILED") from exc
