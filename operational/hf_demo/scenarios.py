"""Demo data are fixed synthetic scenarios. Never accept real case input here."""
import copy
import json
import tempfile
from pathlib import Path
from pensai.service import process
from pensai.rust_check import EngineVerificationError
from pensai.audit import verify

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = {
    "Esempio base": "base",
    "Veto sicurezza su B": "veto",
    "Sicurezza ignota per tutte": "unsafe",
    "Parità": "tie",
    "Dato ignoto": "unknown",
    "Rischio elevato": "risk",
}

def synthetic_request(label):
    if label not in SCENARIOS:
        raise ValueError("Scenario non disponibile")
    req = json.loads((ROOT / "examples/acquisto.json").read_text())
    mode = SCENARIOS[label]
    a,b = req["alternatives"]
    if mode == "veto": b["gates"]["safety"] = "FAIL"; b["values"]={"quality":1,"price":0}
    elif mode == "unsafe":
        for option in (a,b): option["gates"]["safety"] = "UNKNOWN"
    elif mode == "tie": b["values"] = copy.deepcopy(a["values"])
    elif mode == "unknown": a["values"]["quality"] = None
    elif mode == "risk": b["risk_level"] = 0.9
    return req

def evaluate_synthetic(label):
    with tempfile.TemporaryDirectory(prefix="pensai-demo-") as d:
        audit = Path(d)/"demo.sqlite3"
        result = process(synthetic_request(label),audit)
        if result["metadata"]["rust_verification"] != "MATCHED":
            raise EngineVerificationError("RUST_VERIFICATION_FAILED")
        anchor = result["metadata"]["audit"]["head"]
        if not verify(audit,anchor)["valid"]:
            raise EngineVerificationError("AUDIT_UNAVAILABLE")
        return {"scenario":label,"scope":"synthetic_demo_only",
                "audit_retention":"isolated_and_deleted_after_request",
                "result":result}
