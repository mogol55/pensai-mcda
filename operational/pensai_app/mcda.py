"""Entrata 0.2; nessuna conversione implicita dalla scala relativa 0.1."""
from .scoring import evaluate


def rank(request):
    return evaluate(request)
