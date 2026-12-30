"""Unico percorso operativo: validazione, governance, audit prima di restituire un esito."""
import sqlite3
from .core import decide, ValidationError
from .audit import append, AuditError
from .rust_check import verify_rust
from pensai_app.scoring import decode, MAX_BYTES, InputError

MAX_BODY = MAX_BYTES

def process(data, audit_path):
    result = decide(data)
    result["metadata"]["rust_verification"] = verify_rust(data, result)
    try:
        result["metadata"]["audit"] = append(audit_path, result)
    except (sqlite3.Error, OSError, AuditError, UnicodeError, ValueError) as exc:
        raise AuditError("Audit indisponibile o non integro: nessun esito emesso") from exc
    return result
