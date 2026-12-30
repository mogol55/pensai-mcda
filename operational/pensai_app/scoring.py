"""Nucleo MCDA 0.2: calcolo puro, senza autorità decisionale o accesso a I/O."""
from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Iterable

VERSION = "pensai-mcda-0.2"
TIE_TOLERANCE = 1e-9
MAX_BYTES = 1_000_000
MAX_CRITERIA = 100
MAX_ALTERNATIVES = 500
_VERSION_RE = re.compile(r"[0-9]+(?:\.[0-9]+){1,3}\Z")


class InputError(ValueError):
    """Errore pubblico con codice e percorso, senza riportare il dato inserito."""

    def __init__(self, code: str, path: str = "$"):
        self.code, self.path = code, path
        super().__init__(f"{code}: {path}")

    def as_dict(self):
        return {"status": "input_error", "code": self.code, "path": self.path}


def _fail(code, path="$"):
    raise InputError(code, path)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _fail("duplicate_json_key")
        result[key] = value
    return result


def _constant(_):
    _fail("non_finite_number")


def decode(raw: str | bytes) -> dict:
    """JSON UTF-8 rigoroso, duplicati e costanti non finite rifiutati."""
    try:
        if isinstance(raw, bytes):
            if len(raw) > MAX_BYTES:
                _fail("payload_too_large")
            raw = raw.decode("utf-8", errors="strict")
        elif type(raw) is str:
            if len(raw.encode("utf-8", errors="strict")) > MAX_BYTES:
                _fail("payload_too_large")
        else:
            _fail("expected_json")
        payload = json.loads(raw, object_pairs_hook=_unique_pairs, parse_constant=_constant)
    except InputError:
        raise
    except (UnicodeError, ValueError, RecursionError, OverflowError):
        _fail("invalid_json")
    # La validazione completa avviene anche per input Python diretti.
    if type(payload) is not dict:
        _fail("expected_object")
    return payload


def _object(value, required, optional=(), path="$"):
    if type(value) is not dict:
        _fail("expected_object", path)
    if any(type(k) is not str for k in value):
        _fail("invalid_key", path)
    if not set(required) <= value.keys():
        _fail("missing_field", path)
    if value.keys() - set(required) - set(optional):
        _fail("unexpected_field", path)
    return value


def _array(value, limit, path):
    if type(value) is not list:
        _fail("expected_array", path)
    if len(value) > limit:
        _fail("too_many_items", path)
    return value


def _text(value, path, max_len=200):
    if type(value) is not str or not value.strip() or len(value) > max_len:
        _fail("invalid_text", path)
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeError:
        _fail("invalid_utf8", path)
    return value


def _number(value, path):
    if type(value) not in (int, float):
        _fail("expected_number", path)
    try:
        result = float(value)
    except (OverflowError, ValueError):
        _fail("non_finite_number", path)
    if not math.isfinite(result):
        _fail("non_finite_number", path)
    return 0.0 if result == 0 else result


def _canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class Criterion:
    key: str
    label: str
    weight: float
    direction: str
    scale_type: str
    minimum: float
    maximum: float
    unit: str | None
    meaning_min: str | None
    meaning_max: str | None

    def as_dict(self):
        if self.scale_type == "unit":
            scale = {"type": "unit", "meaning_min": self.meaning_min, "meaning_max": self.meaning_max}
        else:
            scale = {"type": "measured", "min": self.minimum, "max": self.maximum, "unit": self.unit}
        return {"key": self.key, "label": self.label, "weight": self.weight,
                "direction": self.direction, "scale": scale}


@dataclass(frozen=True)
class Alternative:
    id: str
    name: str
    values: tuple[tuple[str, float | None], ...]
    source: str | None


@dataclass(frozen=True)
class Validated:
    policy_version: str
    minimum_score: float
    criteria: tuple[Criterion, ...]
    alternatives: tuple[Alternative, ...]
    policy_sha256: str


def validate(payload: dict) -> Validated:
    obj = _object(payload, ("version", "policy", "alternatives"))
    if obj["version"] != VERSION:
        _fail("unsupported_version", "$.version")
    policy = _object(obj["policy"], ("version", "minimum_score", "criteria"), path="$.policy")
    pv = _text(policy["version"], "$.policy.version", 32)
    if not _VERSION_RE.fullmatch(pv):
        _fail("invalid_policy_version", "$.policy.version")
    threshold = _number(policy["minimum_score"], "$.policy.minimum_score")
    if not 0 <= threshold <= 1:
        _fail("out_of_range", "$.policy.minimum_score")
    parsed = []
    seen = set()
    for i, raw in enumerate(_array(policy["criteria"], MAX_CRITERIA, "$.policy.criteria")):
        path = f"$.policy.criteria[{i}]"
        item = _object(raw, ("key", "label", "weight", "direction", "scale"), path=path)
        key = _text(item["key"], path + ".key", 80)
        if key in seen:
            _fail("duplicate_criterion", path)
        seen.add(key)
        label = _text(item["label"], path + ".label")
        weight = _number(item["weight"], path + ".weight")
        if weight < 0:
            _fail("negative_weight", path + ".weight")
        direction = item["direction"]
        if direction not in ("benefit", "cost"):
            _fail("invalid_direction", path + ".direction")
        scale = _object(item["scale"], ("type",), ("min", "max", "unit", "meaning_min", "meaning_max"), path + ".scale")
        if scale["type"] == "unit":
            _object(scale, ("type", "meaning_min", "meaning_max"), path=path + ".scale")
            lo, hi, unit = 0.0, 1.0, None
            meaning_min = _text(scale["meaning_min"], path + ".scale.meaning_min")
            meaning_max = _text(scale["meaning_max"], path + ".scale.meaning_max")
            if meaning_min == meaning_max:
                _fail("indistinct_scale_endpoints", path + ".scale")
        elif scale["type"] == "measured":
            _object(scale, ("type", "min", "max", "unit"), path=path + ".scale")
            lo = _number(scale["min"], path + ".scale.min")
            hi = _number(scale["max"], path + ".scale.max")
            if not lo < hi:
                _fail("invalid_scale_bounds", path + ".scale")
            unit = _text(scale["unit"], path + ".scale.unit", 40)
            meaning_min = meaning_max = None
        else:
            _fail("invalid_scale_type", path + ".scale.type")
        parsed.append(Criterion(key, label, weight, direction, scale["type"], lo, hi, unit, meaning_min, meaning_max))
    criteria = tuple(sorted(parsed, key=lambda c: c.key))
    if not criteria:
        _fail("empty_criteria", "$.policy.criteria")
    if not any(c.weight > 0 for c in criteria):
        _fail("zero_total_weight", "$.policy.criteria")

    alternatives = []
    ids, names = set(), set()
    for i, raw in enumerate(_array(obj["alternatives"], MAX_ALTERNATIVES, "$.alternatives")):
        path = f"$.alternatives[{i}]"
        item = _object(raw, ("id", "name", "values"), ("source",), path)
        aid = _text(item["id"], path + ".id", 80)
        name = _text(item["name"], path + ".name")
        if aid in ids:
            _fail("duplicate_alternative_id", path)
        if name in names:
            _fail("duplicate_alternative_name", path)
        ids.add(aid)
        names.add(name)
        values = _object(item["values"], seen, path=path + ".values")
        normalized_input = []
        for c in criteria:
            raw_value = values[c.key]
            if raw_value is None:
                normalized_input.append((c.key, None))
                continue
            v = _number(raw_value, path + ".values")
            if not c.minimum <= v <= c.maximum:
                _fail("out_of_range", path + ".values")
            normalized_input.append((c.key, v))
        source = _text(item["source"], path + ".source", 1000) if "source" in item else None
        alternatives.append(Alternative(aid, name, tuple(normalized_input), source))
    policy_doc = {"version": pv, "minimum_score": threshold, "criteria": [c.as_dict() for c in criteria]}
    digest = hashlib.sha256(_canonical_json(policy_doc).encode("utf-8")).hexdigest()
    return Validated(pv, threshold, criteria, tuple(sorted(alternatives, key=lambda a: a.id)), digest)


def _utility(value: float, c: Criterion) -> float:
    # Rapporti razionali esatti sui float binari: evitano overflow/cancellazione
    # degli intermedi anche con estremi finiti vicini o di segno opposto.
    lo, hi, x = map(Fraction.from_float, (c.minimum, c.maximum, value))
    ratio = (x - lo) / (hi - lo)
    result = float(ratio if c.direction == "benefit" else 1 - ratio)
    return result


def _weights(criteria):
    # Ridimensionamento prima della somma per evitare overflow di pesi finiti.
    largest = max(c.weight for c in criteria)
    scaled = [c.weight / largest for c in criteria]
    total = math.fsum(scaled)
    return [v / total for v in scaled]


def _bounded(value):
    if not math.isfinite(value) or value < -1e-15 or value > 1 + 1e-15:
        raise ArithmeticError("invalid_internal_score")
    return min(1.0, max(0.0, value))


def score_validated(data: Validated, *, admitted_ids: Iterable[str] | None = None) -> dict:
    """Calcolo puro. admitted_ids proviene SOLO da gate fidati lato server.

    Senza gate: risultato diagnostico. Anche con gate: solo candidato,
    mai raccomandazione, approvazione, autorizzazione o azione.
    """
    alternatives = data.alternatives
    if admitted_ids is not None:
        if isinstance(admitted_ids, (str, bytes)):
            _fail("invalid_gate_result")
        admitted = tuple(admitted_ids)
        if any(type(i) is not str for i in admitted) or len(set(admitted)) != len(admitted):
            _fail("invalid_gate_result")
        if not set(admitted) <= {a.id for a in alternatives}:
            _fail("unknown_gate_id")
        alternatives = tuple(a for a in alternatives if a.id in set(admitted))
    result = {"version": VERSION, "policy_version": data.policy_version,
              "policy_sha256": data.policy_sha256, "minimum_score": data.minimum_score,
              "governance": "not_evaluated", "status": "abstention", "reason": "no_alternatives",
              "winner": None, "tied_ids": [], "ranking": [], "concordance": None,
              "topsis_top_ids": []}
    if not alternatives:
        result["reason"] = "no_admissible_alternatives" if admitted_ids is not None else "no_alternatives"
        return result
    if any(value is None for a in alternatives for _, value in a.values):
        result["reason"] = "unknown_value"
        return result
    weights = _weights(data.criteria)
    rows = []
    for a in alternatives:
        by_key = dict(a.values)
        utilities = [_utility(by_key[c.key], c) for c in data.criteria]
        contributions = [u * w for u, w in zip(utilities, weights)]
        score = _bounded(math.fsum(contributions))
        # TOPSIS: distanza euclidea ponderata, riferimenti fissi.
        # hypot evita underflow inutile nel quadrato di piccoli pesi.
        d_minus = math.hypot(*(u * w for u, w in zip(utilities, weights)))
        d_plus = math.hypot(*((1.0 - u) * w for u, w in zip(utilities, weights)))
        topsis = _bounded(d_minus / (d_minus + d_plus))
        rows.append({"id": a.id, "name": a.name, "score": score, "topsis": topsis,
                     "details": [{"criterion": c.key, "utility": u, "weight": w, "contribution": v}
                                 for c, u, w, v in zip(data.criteria, utilities, weights, contributions)]})
    rows.sort(key=lambda r: (-r["score"], r["id"]))
    top = rows[0]["score"]
    saw_ids = sorted(r["id"] for r in rows if top - r["score"] <= TIE_TOLERANCE)
    best_topsis = max(r["topsis"] for r in rows)
    topsis_ids = sorted(r["id"] for r in rows if best_topsis - r["topsis"] <= TIE_TOLERANCE)
    result.update(ranking=rows, topsis_top_ids=topsis_ids,
                  concordance=(saw_ids == topsis_ids) if len(rows) >= 2 else None,
                  tied_ids=saw_ids if len(saw_ids) > 1 else [])
    if top < data.minimum_score:
        result["reason"] = "below_minimum_score"
    elif len(saw_ids) > 1:
        result.update(status="tie", reason="no_unique_candidate")
    else:
        result.update(status="candidate", reason="saw_candidate", winner=saw_ids[0])
    return result


def evaluate(payload: dict | str | bytes) -> dict:
    return score_validated(validate(decode(payload) if isinstance(payload, (str, bytes)) else payload))


def audit_summary(result: dict) -> dict:
    """Proiezione priva di nomi, fonti, testi e valori grezzi. Non è un audit."""
    return {"version": VERSION, "policy_version": result["policy_version"],
            "policy_sha256": result["policy_sha256"], "status": result["status"],
            "reason": result["reason"], "ranked_count": len(result["ranking"]),
            "tie_count": len(result["tied_ids"]), "concordance": result["concordance"]}
