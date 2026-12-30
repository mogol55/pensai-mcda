"""Audit SQLite a catena hash: non conserva input, fonti o testi personali."""
import hashlib
import hmac
import json
import sqlite3
import re
import os
from pathlib import Path

GENESIS = "0" * 64
class AuditError(RuntimeError):
    pass

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)

def digest(previous, payload):
    return hashlib.sha256((previous + "\n" + payload).encode("utf-8")).hexdigest()

def _connect(path):
    # Creare soltanto un nuovo archivio privato; i file esistenti non vengono chmod.
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    except FileExistsError:
        pass
    conn = sqlite3.connect(path, timeout=10)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, payload TEXT NOT NULL, previous TEXT NOT NULL, hash TEXT NOT NULL)")
        conn.commit()
        return conn
    except Exception:
        conn.close()
        raise

def _verify(conn):
    previous, expected = GENESIS, 1
    for seq, payload, prev, hash_ in conn.execute("SELECT seq,payload,previous,hash FROM events ORDER BY seq"):
        if (not isinstance(payload, str) or not isinstance(prev, str) or not isinstance(hash_, str) or
                seq != expected or prev != previous or not hmac.compare_digest(hash_, digest(previous, payload))):
            raise AuditError("Catena audit non integra")
        previous, expected = hash_, expected + 1
    return {"events": expected-1, "head": previous, "valid": True}

def verify(path, expected_head=None):
    if expected_head is not None and not re.fullmatch(r"[a-f0-9]{64}", expected_head):
        raise AuditError("Ancora esterna non valida")
    if not Path(path).is_file():
        raise AuditError("Archivio audit inesistente")
    conn = None
    try:
        conn = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, timeout=10)
        result = _verify(conn)
        if expected_head is not None and not hmac.compare_digest(result["head"], expected_head):
            raise AuditError("Testa audit diversa dall'ancora esterna")
        return result
    except (sqlite3.Error, OSError, UnicodeError, ValueError) as exc:
        raise AuditError("Archivio audit non leggibile o non integro") from exc
    finally:
        if conn is not None:
            conn.close()


def append(path, result):
    m = result["metadata"]
    v = result["via_unica"]
    entry = {
        "request_id": m["request_id"], "timestamp": m["timestamp"],
        "algorithm_version": m["algorithm_version"], "software_version": m["software_version"],
        "foundation_version": m["foundation_version"],
        "governance_version": m["governance_version"],
        "scoring_version": m["scoring_version"],
        "rust_verification": m.get("rust_verification", "NOT_REQUESTED"),
        "policy_version": m["policy_version"], "minimum_score": m["minimum_score"],
        "policy_sha256": m["policy_sha256"],
        "scoring_policy_sha256": m["scoring_policy_sha256"],
        "reason_code": v["reason_code"], "status": v["status"],
        "score": v["score"], "risk_level": v["risk_level"], "confidence": v["confidence"],
        "options_count": len(result["options"]), "eligible_count": len(result["options_eligible"]),
        "review_triggers": v["review_triggers"], "tie_count": len(result["diagnostic"]["tied_ids"]),
        "ranked_count": len(result["diagnostic"]["ranking"]), "concordance": result["diagnostic"]["concordance"]
    }
    payload = canonical(entry)
    conn = _connect(path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        integrity = _verify(conn)
        previous = integrity["head"]
        hash_ = digest(previous, payload)
        conn.execute("INSERT INTO events(seq,payload,previous,hash) VALUES(?,?,?,?)",
                     (integrity["events"]+1, payload, previous, hash_))
        conn.commit()
        return {"sequence": integrity["events"]+1, "head": hash_}
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
