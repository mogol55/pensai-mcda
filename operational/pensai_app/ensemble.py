"""Entrata storicamente detta robust_rank: solo concordanza diagnostica."""
from .scoring import evaluate


def robust_rank(request):
    return evaluate(request)
