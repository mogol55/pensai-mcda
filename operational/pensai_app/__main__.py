"""Compatibilità con l'avvio RC1: inoltra all'unica CLI pensai."""
import argparse
import sys
from pensai.__main__ import main as foundation_main

def main():
    parser = argparse.ArgumentParser(description="PensAI MCDA 0.2 unificato")
    parser.add_argument("request", nargs="?")
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--audit", default="pensai_mcda_rc5_audit.sqlite3")
    args = parser.parse_args()
    if args.serve and args.request is None:
        sys.argv = ["pensai","--audit",args.audit,"serve","--port",str(args.port)]
    elif args.request and not args.serve:
        sys.argv = ["pensai","--audit",args.audit,"decide",args.request]
    else:
        parser.error("specificare un file JSON oppure --serve")
    return foundation_main()

if __name__ == "__main__":
    raise SystemExit(main())
