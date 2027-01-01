"""Governance originale adattata a MCDA 0.2: gate, esito formale, nessuna azione.

La policy fondativa resta fissa. Il nucleo scoring.py è l'unico calcolo.
"""
from datetime import datetime, date, timezone
import hashlib
import json
import re
import uuid
from . import __version__, FOUNDATION_VERSION, ALGORITHM_VERSION, GOVERNANCE_VERSION
from pensai_app.scoring import (
    VERSION, TIE_TOLERANCE, InputError, validate, score_validated,
    _number, _weights,
)

GATES = ("logic", "ethics", "safety", "feasibility", "uncertainty", "revisability", "risk_minimization")
STATES = ("PASS", "FAIL", "UNKNOWN")
PRIORITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
POLICY = {
    "risk_threshold": 0.7,
    # Regola fondativa: nessuna pretesa di rischio nullo; riduzione dichiarata e non compensabile.
    "residual_risk_zero_allowed": False,
    "risk_minimization_gate_required": True,
    # Soglia fondativa di revisione: distinta dal minimo MCDA,
    # che può causare astensione prima di selezionare un candidato.
    "score_threshold": 0.4,
    "confidence_threshold": 0.4,
    "critical_priority_requires_review": True,
    "evidence_requires_independent_attestation": True,
    "tie_tolerance": TIE_TOLERANCE,
    "unknown_admissible_rating": "abstain_without_ranking",
    "deadline_mode": "validated_only",
    "execution_authorized": False,
}
class ValidationError(InputError):
    def __init__(self, path, code="invalid_governance_input"):
        super().__init__(code, path)

def require_obj(x, fields, path, optional=()):
    if type(x) is not dict:
        raise ValidationError(path, "expected_object")
    if set(fields) - x.keys():
        raise ValidationError(path, "missing_field")
    if x.keys() - set(fields) - set(optional):
        raise ValidationError(path, "unexpected_field")
    return x

def token(x, field):
    if not isinstance(x, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,39}", x):
        raise ValidationError(field, "invalid_pseudonymous_id")
    return x

def short_text(x, field, limit=500):
    if not isinstance(x, str) or not x.strip() or len(x) > limit:
        raise ValidationError(field, "invalid_text")
    try:
        x.encode("utf-8", errors="strict")
    except UnicodeError:
        raise ValidationError(field, "invalid_utf8") from None
    return x.strip()

def redact(s):
    # Riduzione PII ovvie; non è un anonimizzatore universale.
    s = re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b", "[EMAIL]", s, flags=re.I)
    s = re.sub(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b", "[CF]", s, flags=re.I)
    s = re.sub(r"\b(?:[A-Z]{2}\d{2}[A-Z0-9]{11,30})\b", "[IBAN]", s, flags=re.I)
    return re.sub(r"(?<!\w)\+?\d(?:[ .()-]*\d){7,}(?!\w)", "[NUMERO]", s)

def unit(x, path, nullable=False):
    if x is None and nullable:
        return None
    v = _number(x, path)
    if not 0 <= v <= 1:
        raise ValidationError(path, "out_of_range")
    return v

def enum(x, values, field):
    if not isinstance(x, str) or x not in values:
        raise ValidationError(field, "invalid_enum")
    return x

def normalize(data):
    """Schema unificato. Convalida tutti i dati, anche le opzioni escluse."""
    require_obj(data, ("version","policy","case","alternatives"), "$")
    case = require_obj(data["case"], ("title","objective","deadline","priority","proposer_id"), "$.case")
    title = short_text(case["title"], "$.case.title")
    objective = short_text(case["objective"], "$.case.objective")
    deadline = case["deadline"]
    if not isinstance(deadline, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline):
        raise ValidationError("$.case.deadline", "invalid_date")
    try:
        date.fromisoformat(deadline)
    except ValueError:
        raise ValidationError("$.case.deadline", "invalid_date") from None
    priority = enum(case["priority"], PRIORITIES, "$.case.priority")
    proposer = token(case["proposer_id"], "$.case.proposer_id")
    raw = data["alternatives"]
    # Lo stesso contratto ammette l'elenco vuoto con astensione esplicita.
    if type(raw) is not list or len(raw) > 50:
        raise ValidationError("$.alternatives", "too_many_or_invalid_alternatives")
    scoring_alternatives, options = [], {}
    for i, opt in enumerate(raw):
        p = f"$.alternatives[{i}]"
        require_obj(opt, ("id","name","values","gates","risk_level","confidence","evidence"), p, ("source",))
        oid = token(opt["id"], p+".id")
        if oid in options:
            raise ValidationError(p+".id", "duplicate_alternative_id")
        name = short_text(opt["name"], p+".name", 200)
        gates = require_obj(opt["gates"], GATES, p+".gates")
        gates = {k: enum(gates[k], STATES, p+".gates."+k) for k in GATES}
        risk = unit(opt["risk_level"], p+".risk_level", True)
        if risk == 0:
            raise ValidationError(p+".risk_level", "zero_residual_risk_forbidden")
        confidence = unit(opt["confidence"], p+".confidence", True)
        ev = opt["evidence"]
        if not isinstance(ev, list) or len(ev) > 30:
            raise ValidationError(p+".evidence", "invalid_evidence_list")
        evidence = []
        refs = set()
        for j, r in enumerate(ev):
            q = f"{p}.evidence[{j}]"
            require_obj(r, ("source_id","reviewer_id","outcome","independent_attestation"), q)
            source_id = token(r["source_id"], q+".source_id")
            reviewer_id = token(r["reviewer_id"], q+".reviewer_id")
            if source_id.casefold() in refs:
                raise ValidationError(q+".source_id", "duplicate_evidence_source")
            refs.add(source_id.casefold())
            if type(r["independent_attestation"]) is not bool:
                raise ValidationError(q+".independent_attestation", "expected_boolean")
            evidence.append({
                "source_id": source_id, "reviewer_id": reviewer_id,
                "outcome": enum(r["outcome"], ("SUPPORTS","CONTRADICTS","UNDETERMINED"), q+".outcome"),
                "independent_attestation": r["independent_attestation"],
            })
        item = {"id": oid, "name": name, "values": opt["values"]}
        if "source" in opt: item["source"] = opt["source"]
        scoring_alternatives.append(item)
        options[oid] = {"id": oid, "label": redact(name), "gates": gates,
                        "risk_level": risk, "confidence": confidence, "evidence": evidence}
    scoring = validate({"version": data["version"], "policy": data["policy"], "alternatives": scoring_alternatives})
    state = {"title": redact(title), "objective": redact(objective), "deadline": deadline, "priority": priority}
    return state, proposer, options, scoring

def evidence_gate(evidence, proposer):
    """Regola originale: attestazioni dichiarate, non verifica dell'identità."""
    if any(r["outcome"] == "CONTRADICTS" for r in evidence):
        return "FAIL"
    if any(r["outcome"] == "UNDETERMINED" for r in evidence):
        return "UNKNOWN"
    if any(r["outcome"] == "SUPPORTS" and r["independent_attestation"] and
           r["reviewer_id"].casefold() != proposer.casefold() for r in evidence):
        return "PASS"
    return "UNKNOWN"

def evaluate(option, proposer, values):
    """Gate originali e completezza, senza calcolare punteggi per gli esclusi."""
    gates = {**option["gates"], "evidence": evidence_gate(option["evidence"], proposer)}
    reasons = [f"{k}: {v}" for k, v in gates.items() if v != "PASS"]
    for field in ("risk_level", "confidence"):
        if option[field] is None: reasons.append(field+": UNKNOWN")
    passed_non_rating_gates = not reasons
    missing = [k for k, v in values if v is None]
    # Non inserire chiavi dei criteri (testo libero) nei motivi di audit.
    if missing: reasons.append("ratings: UNKNOWN")
    return {"id": option["id"], "label": option["label"], "gates": gates,
            "eligible": not reasons, "exclusion_reasons": reasons,
            "score": None, "risk_level": option["risk_level"], "confidence": option["confidence"],
            "ratings": dict(values), "evidence_count": len(option["evidence"]),
            "confidence_kind": "declared_not_calibrated"}, passed_non_rating_gates

def _policy_digest(scoring):
    document = {"governance_version": GOVERNANCE_VERSION, "algorithm_version": ALGORITHM_VERSION,
                "scoring_version": VERSION, "scoring_policy_sha256": scoring.policy_sha256,
                "gates": list(GATES), "policy": POLICY}
    return hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()

def decide(data):
    state, proposer, options, scoring = normalize(data)
    assessed, gate_admitted = [], []
    for alt in scoring.alternatives:
        assessment, passes = evaluate(options[alt.id], proposer, alt.values)
        assessed.append(assessment)
        # Anche un rating ignoto dopo gate PASS deve raggiungere il nucleo,
        # che si astiene globalmente senza classificare.
        if passes: gate_admitted.append(alt.id)
    diagnostic = score_validated(scoring, admitted_ids=gate_admitted)
    diagnostic["governance"] = "formal_gates_applied"
    # La classifica espone label redatte e nessuna fonte o reviewer.
    assessments = {o["id"]: o for o in assessed}
    for r in diagnostic["ranking"]:
        r["name"] = assessments[r["id"]]["label"]
        assessments[r["id"]]["score"] = r["score"]
    eligible_ids = [r["id"] for r in diagnostic["ranking"]]
    if not eligible_ids:
        # L'ammissibilità formale resta indicata anche se non si classifica.
        eligible_ids = sorted(o["id"] for o in assessed if o["eligible"])
    selected = assessments[diagnostic["winner"]] if diagnostic["status"] == "candidate" else None
    triggers = []
    reason = diagnostic["reason"]
    if selected:
        # Questi trigger fondativi non sono configurabili dal richiedente.
        if selected["risk_level"] > POLICY["risk_threshold"]: triggers.append("RISK_GT_0_7")
        if selected["score"] < POLICY["score_threshold"]: triggers.append("SCORE_LT_0_4")
        if selected["confidence"] < POLICY["confidence_threshold"]: triggers.append("DECLARED_CONFIDENCE_LT_0_4")
        if state["priority"] == "CRITICAL": triggers.append("PRIORITY_CRITICAL")
        status = "APPROVAZIONE_UMANA_RICHIESTA" if triggers else "RACCOMANDAZIONE"
        reasons = ["Tutte le condizioni formali di ammissibilità dichiarate sono soddisfatte.",
                   "Punteggio SAW massimo univoco e soglia minima raggiunta; minimizzazione del rischio dichiarata, non certificata."]
    else:
        status = "ASTENSIONE"
        if reason == "unknown_value": triggers = ["UNKNOWN_RATING"]; reasons = ["Valutazione ignota dopo i controlli formali.", "Nessuna classifica giustificata."]
        elif reason == "below_minimum_score": triggers = ["BELOW_MINIMUM_SCORE"]; reasons = ["Nessuna alternativa raggiunge la soglia minima dichiarata.", "Non è giustificato imporre una scelta."]
        elif reason == "no_unique_candidate": triggers = ["TIE"]; reasons = ["Parità entro la tolleranza 1e-9.", "Nessun vincitore univoco."]
        else: triggers = ["NO_ELIGIBLE_OPTION"]; reasons = ["Nessuna alternativa supera tutti i controlli formali.", "Non è giustificato imporre una scelta."]
    via = {"option_id": selected["id"] if selected else None, "status": status,
           "score": selected["score"] if selected else None, "confidence": selected["confidence"] if selected else None,
           "risk_level": selected["risk_level"] if selected else None,
           "reasons": reasons, "review_triggers": triggers, "reason_code": reason}
    actions = {
        "24h": ["Controllare le cause di astensione e raccogliere evidenze mancanti." if not selected
                else "Presentare l'esito formale e le evidenze a un responsabile umano."],
        "72h": ["Richiedere verifica indipendente delle valutazioni e delle mitigazioni del rischio residuo; ricalcolare se cambiano."],
        "7-30gg": ["Registrare risultati osservati, errori e proposta di revisione delle regole."]}
    if status != "RACCOMANDAZIONE":
        actions["24h"].append("Non procedere senza nuova valutazione e controllo umano.")
    return {
        "normalized_state": state,
        "weights": dict(zip((c.key for c in scoring.criteria), _weights(scoring.criteria))),
        "options": assessed, "options_eligible": eligible_ids,
        "diagnostic": diagnostic, "via_unica": via, "actions": actions,
        "non_fare": ["Non interpretare score/confidence come probabilità di successo.",
                     "Non scambiare le attestazioni fornite per una verifica effettiva del motore.",
                     "Non automatizzare decisioni ad alto impatto o vincolanti.",
                     "Non dichiarare rischio residuo nullo né sostituirlo con una stima positiva fittizia."],
        "signals": ["Nuova evidenza o contraddizione", "Variazione di rischio, fattibilità o condizioni",
                    "Esito osservato divergente dalle stime",
                    "Disponibile una mitigazione ulteriore o un’alternativa comparabile a rischio inferiore"],
        "metadata": {"algorithm_version": ALGORITHM_VERSION, "foundation_version": FOUNDATION_VERSION,
                     "software_version": __version__, "governance_version": GOVERNANCE_VERSION,
                     "scoring_version": VERSION, "timestamp": datetime.now(timezone.utc).isoformat(),
                     "request_id": str(uuid.uuid4()), "policy": dict(POLICY),
                     "policy_version": scoring.policy_version, "minimum_score": scoring.minimum_score,
                     "scoring_policy_sha256": scoring.policy_sha256, "policy_sha256": _policy_digest(scoring),
                     "evidence_verification": "DECLARED_ATTESTATIONS_ONLY", "execution_authorized": False,
                     "scope": "formal_decision_support_only"},
        "output_formatted": {"status": status, "selected_option_id": via["option_id"],
                             "summary": "Esito formale, non certificazione di verità né autorizzazione ad agire."}
    }
