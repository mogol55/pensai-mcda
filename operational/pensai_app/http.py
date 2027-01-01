"""Alias dell'unico server governato: nessun percorso decisionale alternativo."""
from pensai.http import make_server

def serve(port=8766, audit_path="pensai_mcda_rc5_audit.sqlite3"):
    with make_server("127.0.0.1", port, audit_path) as server:
        print(f"PensAI MCDA 0.2: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
