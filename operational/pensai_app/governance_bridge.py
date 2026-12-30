"""Punto interno di calcolo. Non è un servizio decisionale; usare pensai.service.process."""
from .scoring import decode, validate, score_validated, audit_summary

def evaluate_after_gates(request, admitted_ids):
    if admitted_ids is None:
        raise ValueError("gate_results_required")
    validated = validate(decode(request) if isinstance(request, (str, bytes)) else request)
    result = score_validated(validated, admitted_ids=admitted_ids)
    return result, audit_summary(result)
