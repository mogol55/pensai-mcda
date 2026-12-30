"""Collaudo HTTP indipendente, Python 3 standard library, dopo cargo build --release."""
import http.client
import json
from pathlib import Path
import socket
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[1]
exe = Path(sys.argv[1]) if len(sys.argv)>1 else root/"target"/"release"/"pensai-mcda"
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
proc=subprocess.Popen([str(exe.resolve()),"--serve","--port",str(port)],cwd=root)
origin=f"http://127.0.0.1:{port}"
try:
    def call(method,path,body=None,headers=None):
        with_connection=http.client.HTTPConnection("127.0.0.1",port,timeout=3)
        try:
            with_connection.request(method,path,body=body,headers=headers or {})
            response=with_connection.getresponse()
            return response.status,dict(response.getheaders()),response.read()
        finally:
            with_connection.close()
    for _ in range(50):
        try:
            status,headers,ui=call("GET","/")
            break
        except OSError:
            if proc.poll() is not None: raise RuntimeError("Il server è terminato")
            time.sleep(.1)
    else: raise RuntimeError("Server non raggiungibile")
    assert status==200 and b"Governance originale non collegata" in ui
    assert {k.lower():v for k,v in headers.items()}["cache-control"]=="no-store"
    request=(root/"examples/acquisto.json").read_bytes()
    good={"Content-Type":"application/json","Origin":origin}
    status,_,raw=call("POST","/api/evaluate",request,good)
    assert status==200
    result=json.loads(raw)
    expected=json.loads(subprocess.check_output([str(exe.resolve()),str(root/"examples/acquisto.json")]))
    assert result==expected and result["authorization"] is False
    assert call("POST","/api/evaluate",request,{**good,"Origin":"https://example.invalid"})[0]==403
    assert call("GET","/",headers={"Host":"example.invalid"})[0]==403
    status,_,raw=call("POST","/api/evaluate",b'{"x":NaN}',good)
    assert status==400 and json.loads(raw)["code"]=="non_finite_number"
    assert call("POST","/api/evaluate",request,{**good,"Content-Type":"text/plain"})[0]==415
    print("HTTP smoke: OK (UI, no-store, CLI parity, Host, Origin, malformed input, MIME)")
finally:
    proc.terminate()
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
