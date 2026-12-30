"""Facciata operativa: usa esclusivamente il servizio della governance con audit."""
from pensai.service import process, decode

def real_decision(request, audit_path):
    return process(decode(request) if isinstance(request, (str, bytes)) else request, audit_path)
