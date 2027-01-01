import argparse
import json
import os
import sqlite3
import sys
from . import __version__
from pensai_app.scoring import InputError
from .service import process, decode, MAX_BODY
from .audit import verify, AuditError
from .rust_check import EngineVerificationError
from .http import make_server

def main():
    parser = argparse.ArgumentParser(prog="python -m pensai")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--audit", default=os.environ.get("PENSAI_AUDIT", "pensai_mcda_rc5_audit.sqlite3"))
    sub = parser.add_subparsers(dest="command", required=True)
    cli = sub.add_parser("decide")
    cli.add_argument("input", help="Percorso JSON, oppure - per stdin")
    v = sub.add_parser("audit-verify")
    v.add_argument("--expected-head")
    api = sub.add_parser("serve")
    api.add_argument("--host", default="127.0.0.1")
    api.add_argument("--port", type=int, default=8766)
    args = parser.parse_args()
    try:
        if args.command == "decide":
            if args.input == "-": raw = sys.stdin.buffer.read(MAX_BODY+1)
            else:
                with open(args.input, "rb") as f: raw = f.read(MAX_BODY+1)
            result = process(decode(raw), args.audit)
        elif args.command == "audit-verify":
            result = verify(args.audit, args.expected_head)
        else:
            server = make_server(args.host, args.port, args.audit, os.environ.get("PENSAI_API_TOKEN"))
            with server:
                print(f"PENSAI in ascolto su {args.host}:{server.server_port}", file=sys.stderr, flush=True)
                server.serve_forever()
            return 0
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
        return 0
    except (InputError, AuditError, EngineVerificationError, OSError, sqlite3.Error, ValueError) as exc:
        # Non mostrare path o dati contenuti in eccezioni I/O.
        msg = str(exc) if isinstance(exc, (InputError, AuditError, EngineVerificationError)) else "Configurazione, file o servizio non valido"
        payload = exc.as_dict() if isinstance(exc, InputError) else {"error": msg}
        print(json.dumps(payload, ensure_ascii=True), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
