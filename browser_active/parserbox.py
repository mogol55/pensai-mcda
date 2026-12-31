"""Bounded HTML/CSS parser subprocess, fail-closed seccomp allowlist."""
import dataclasses, json, os, resource, subprocess, sys, tempfile, re
from pathlib import Path
from urllib.parse import urlsplit
from engine import NavError,address
from jsbox import prepare,install_filter,probe_filter,write_result
MAX_INPUT=16*1024*1024
MAX_OUTPUT=10*1024*1024
MAX_HTML=1_500_000

def _input(raw,base,css,header):
    if not isinstance(raw,str) or len(raw)>MAX_HTML or not isinstance(css,str) or len(css)>512*1024 or not isinstance(header,str) or len(header)>8192:raise NavError("PARSER_INPUT_LIMITE")
    if address(base)!=base:raise NavError("PARSER_ORIGINE_NON_VALIDA")

def _validate(payload,base):
    from render import Span,MAX_CHARS,MAX_SPANS
    from styles import Form
    if type(payload)!=dict or set(payload)!={"title","spans","restrictions","sheets","forms","policy"}:raise NavError("PARSER_OUTPUT_INVALIDO")
    title=payload["title"];policy=payload["policy"]
    if not isinstance(title,str) or len(title)>300 or policy not in ("","CSP_HEADER","CSP_META","BASE_NON_SUPPORTATO"):raise NavError("PARSER_OUTPUT_INVALIDO")
    origin=urlsplit(base).hostname
    def host_url(u,same=False):
        if not isinstance(u,str) or address(u)!=u or (same and urlsplit(u).hostname!=origin):raise NavError("PARSER_URL_INVALIDO")
    def string_list(rows,count,maxchars):
        if type(rows)!=list or len(rows)>count or any(not isinstance(x,str) or len(x)>maxchars for x in rows):raise NavError("PARSER_OUTPUT_INVALIDO")
    string_list(payload["restrictions"],30,300)
    string_list(payload["sheets"],4,4096)
    for u in payload["sheets"]:host_url(u,True)
    spans=[];total=0
    if type(payload["spans"])!=list or len(payload["spans"])>MAX_SPANS:raise NavError("PARSER_OUTPUT_INVALIDO")
    for row in payload["spans"]:
        if type(row)!=dict or set(row)!={f.name for f in dataclasses.fields(Span)}:raise NavError("PARSER_OUTPUT_INVALIDO")
        if not isinstance(row["text"],str) or not isinstance(row["role"],str) or row["role"] not in {"normal","h1","h2","h3","h4","h5","h6","code","quote","muted","rule","image","form"}:raise NavError("PARSER_OUTPUT_INVALIDO")
        total+=len(row["text"])
        if total>MAX_CHARS:raise NavError("PARSER_OUTPUT_INVALIDO")
        for key in ("bold","italic","underline"):
            if type(row[key])!=bool:raise NavError("PARSER_OUTPUT_INVALIDO")
        for key in ("color","background"):
            if not isinstance(row[key],str) or (row[key] and not re.fullmatch(r"#[0-9a-f]{6}",row[key])):raise NavError("PARSER_OUTPUT_INVALIDO")
        for key,lo,hi in (("size",0,30),("indent",0,100),("line_gap",0,15),("form",-1,31)):
            if type(row[key])!=int or not lo<=row[key]<=hi:raise NavError("PARSER_OUTPUT_INVALIDO")
        if row["align"] not in ("","left","center","right"):raise NavError("PARSER_OUTPUT_INVALIDO")
        for key in ("link","image"):
            if not isinstance(row[key],str):raise NavError("PARSER_OUTPUT_INVALIDO")
            if row[key]:host_url(row[key],key=="image")
        spans.append(Span(**row))
    forms=[]
    if type(payload["forms"])!=list or len(payload["forms"])>32:raise NavError("PARSER_OUTPUT_INVALIDO")
    for row in payload["forms"]:
        if type(row)!=dict or set(row)!={"action","fields","valid"} or type(row["valid"])!=bool or type(row["fields"])!=list or len(row["fields"])>8:raise NavError("PARSER_OUTPUT_INVALIDO")
        if row["action"]:host_url(row["action"],True)
        elif row["valid"]:raise NavError("PARSER_OUTPUT_INVALIDO")
        fields=[]
        for pair in row["fields"]:
            if type(pair)!=list or len(pair)!=2 or not all(isinstance(x,str) and len(x)<=100 for x in pair):raise NavError("PARSER_OUTPUT_INVALIDO")
            fields.append(tuple(pair))
        forms.append(Form(row["action"],fields,row["valid"]))
    if policy and (payload["sheets"] or forms or any(s.image or s.form>=0 for s in spans)):raise NavError("PARSER_POLICY_INVALIDA")
    if any(s.form>=len(forms) for s in spans if s.form>=0):raise NavError("PARSER_OUTPUT_INVALIDO")
    return title,spans,payload["restrictions"],payload["sheets"],forms,policy

def parse(raw,base,css="",header=""):
    _input(raw,base,css,header)
    try:
        data=json.dumps([raw,base,css,header],ensure_ascii=True).encode()
        if len(data)>MAX_INPUT:raise NavError("PARSER_INPUT_LIMITE")
        with tempfile.TemporaryDirectory(prefix="pensai-parser-") as cwd, tempfile.TemporaryFile(dir=cwd) as out:
            p=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker"],input=data,stdout=out,stderr=subprocess.DEVNULL,timeout=10,cwd=cwd,env={"LANG":"C.UTF-8","PATH":"/usr/bin:/bin","PYTHONNOUSERSITE":"1"},close_fds=True)
            out.seek(0);result=out.read(MAX_OUTPUT+1)
        if p.returncode or len(result)>MAX_OUTPUT:raise NavError("PARSER_WORKER_INTERROTTO")
        obj=json.loads(result)
        if "error" in obj:raise NavError(obj["error"])
        if obj.get("probe")!={"open":True,"socket":True,"exec":True}:raise NavError("PARSER_SANDBOX_NON_VERIFICATA")
        return _validate(obj["payload"],base)
    except NavError:raise
    except (OSError,ValueError,TypeError,KeyError,subprocess.TimeoutExpired) as e:raise NavError("PARSER_WORKER_FALLITO") from e

if __name__=="__main__":
    try:
        if sys.argv[1:]!=["--worker"]:raise NavError("PARSER_WORKER_NON_VALIDO")
        from render import prepare_html
        from policy import document_policy
        # Import every parser dependency before applying syscall restrictions.
        raw,base,css,header=json.loads(sys.stdin.buffer.read(MAX_INPUT+1));_input(raw,base,css,header)
        _,S,prctl=prepare()
        resource.setrlimit(resource.RLIMIT_AS,(256*1024*1024,256*1024*1024))
        resource.setrlimit(resource.RLIMIT_CPU,(6,6))
        resource.setrlimit(resource.RLIMIT_FSIZE,(MAX_OUTPUT,MAX_OUTPUT))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        os.closerange(3,1024);resource.setrlimit(resource.RLIMIT_NOFILE,(3,3))
        install_filter(S,prctl);probe=probe_filter()
        title,spans,restrictions,sheets,forms=prepare_html(raw,base,css,header)
        payload={"title":title,"spans":[dataclasses.asdict(x) for x in spans],"restrictions":restrictions,"sheets":sheets,"forms":[dataclasses.asdict(x) for x in forms],"policy":document_policy(raw,header)}
        result={"probe":probe,"payload":payload}
    except NavError as e:result={"error":e.code}
    except Exception:result={"error":"PARSER_SANDBOX_O_RENDERING_FALLITO"}
    try:write_result(result)
    finally:os._exit(0)
