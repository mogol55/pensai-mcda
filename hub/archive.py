#!/usr/bin/env python3
"""PENSAI Connect: local, metadata-only evidence-of-result journal, not the RC4 audit."""
import argparse, datetime as dt, hashlib, json, os, re, sqlite3, stat, sys
from pathlib import Path
APP_ID=0x50484E32  # PHN2; new isolated Hub journal, no migration of an existing Connect DB.
VER=2
ZERO="0"*64
CAPSULE_KEYS={"format","software_version","algorithm_version","request_id","timestamp","status","rust_verification","execution_authorized","audit_sequence","audit_head","risolvo_sha256","browser_sha256"}
CAPSULE_KEYS_V2=(CAPSULE_KEYS-{"risolvo_sha256"})|{"draft_source","source_sha256","pap_sha256","pap_preflight"}
SOURCES={"MANUAL","RISOLVO","WORKER","ORCHESTRATOR","LAYER","FOUNDATION","CORE_UNICO"}
STATUS={"RACCOMANDAZIONE","ASTENSIONE","APPROVAZIONE_UMANA_RICHIESTA"}
FEEDBACK={"POSITIVE","NEGATIVE","NEUTRAL","UNVERIFIED"}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def canonical(obj): return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def hashobj(obj):return hashlib.sha256(canonical(obj).encode()).hexdigest()
def pairs(items):
    result={}
    for k,v in items:
        require(k not in result,"chiave JSON duplicata")
        result[k]=v
    return result
def load(path):
    with open(path,"rb") as f:raw=f.read(65537)
    require(len(raw)<=65536,"capsula troppo grande")
    return json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("numero non valido")))
def hexhash(v):return isinstance(v,str) and re.fullmatch(r"[a-f0-9]{64}",v) is not None
def uuid(v):return isinstance(v,str) and re.fullmatch(r"[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}",v) is not None
def timestamp(v):
    if not isinstance(v,str) or len(v)>40:return False
    try:return dt.datetime.fromisoformat(v.replace("Z","+00:00")).tzinfo is not None and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}T[0-9:.]+(?:Z|[+-]\d{2}:\d{2})",v))
    except ValueError:return False
def validate(env):
    require(type(env) is dict and set(env)=={"payload","sha256"} and hexhash(env["sha256"]),"involucro non valido")
    p=env["payload"]
    require(type(p) is dict and (set(p)==CAPSULE_KEYS or set(p)==CAPSULE_KEYS_V2),"campi non autorizzati o mancanti")
    require(((p["format"]=="PENSAI_EXPERIENCE_0.1" and set(p)==CAPSULE_KEYS) or (p["format"]=="PENSAI_EXPERIENCE_0.2" and set(p)==CAPSULE_KEYS_V2)) and p["software_version"]=="0.2.0rc4" and p["algorithm_version"]=="PENSAI_RISOLVO_2.1","versione non compatibile")
    require(uuid(p["request_id"]) and timestamp(p["timestamp"]), "ID o timestamp non valido")
    require(type(p["status"]) is str and p["status"] in STATUS and p["rust_verification"]=="MATCHED" and p["execution_authorized"] is False,"garanzie RC4 mancanti")
    require(type(p["audit_sequence"]) is int and 0<p["audit_sequence"]<=2**53-1 and hexhash(p["audit_head"]),"riferimento audit non valido")
    if p["format"]=="PENSAI_EXPERIENCE_0.1":
        require(p["risolvo_sha256"] is None or hexhash(p["risolvo_sha256"]),"hash RISOLVO non valido")
    else:
        require(type(p["draft_source"]) is str and p["draft_source"] in SOURCES,"sorgente Hub non valida")
        require((p["draft_source"]=="MANUAL" and p["source_sha256"] is None) or (p["draft_source"]!="MANUAL" and hexhash(p["source_sha256"])),"hash sorgente Hub non valido")
        require((p["pap_sha256"] is None and p["pap_preflight"]=="NOT_ATTACHED") or (hexhash(p["pap_sha256"]) and p["pap_preflight"]=="STRUCTURALLY_READY"),"preflight PAP non valido")
    b=p["browser_sha256"]
    require(type(b) is list and len(b)<=5 and all(hexhash(x) for x in b) and b==sorted(set(b)),"hash Browser non validi")
    require(hashobj(p)==env["sha256"],"impronta capsula non coincidente")
    return p
def open_archive(path,create=False):
    p=Path(path).expanduser().absolute()
    require(not p.is_symlink(),"link simbolico non ammesso")
    if not p.exists():
        require(create,"archivio non esiste")
        p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        require(not p.parent.is_symlink() and stat.S_IMODE(p.parent.stat().st_mode)&0o077==0,"cartella archivio non privata (0700 richiesto)")
        fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        try:
            db=sqlite3.connect(p)
            db.executescript(f"""PRAGMA application_id={APP_ID}; PRAGMA user_version={VER};
             CREATE TABLE events(sequence INTEGER PRIMARY KEY,kind TEXT NOT NULL,request_id TEXT NOT NULL,payload TEXT NOT NULL,previous_hash TEXT NOT NULL,event_hash TEXT NOT NULL);
             CREATE UNIQUE INDEX unique_decision ON events(request_id) WHERE kind='CAPSULE';
             """)
            db.commit()
        except BaseException:
            if "db" in locals():db.close()
            raise
        return db
    st=p.stat()
    require(stat.S_ISREG(st.st_mode) and stat.S_IMODE(st.st_mode)&0o077==0,"archivio non privato (0600 richiesto)")
    with sqlite3.connect(p.as_uri()+"?mode=ro",uri=True) as db:
        require(db.execute("PRAGMA application_id").fetchone()[0]==APP_ID and db.execute("PRAGMA user_version").fetchone()[0]==VER,"database non Hub 0.2: nessuna modifica")
        require(db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='events'").fetchone() is not None,"schema Hub mancante")
    db=sqlite3.connect(p.as_uri()+("?mode=rw" if create else "?mode=ro"),uri=True)
    return db
def verify(db):
    head=ZERO;count=0;decisions=set()
    require(db.execute("PRAGMA quick_check").fetchone()[0]=="ok","integrita SQLite non valida")
    for seq,k,r,raw,previous,stored in db.execute("SELECT sequence,kind,request_id,payload,previous_hash,event_hash FROM events ORDER BY sequence"):
        count+=1
        require(seq==count and previous==head and uuid(r),"ordine o concatenazione non valida")
        p=json.loads(raw,object_pairs_hook=pairs)
        if k=="CAPSULE":
            require(set(p)=={"capsule","trust"} and p["trust"]=="DECLARED_NOT_AUTHENTICATED","capsula archiviata non valida")
            require(validate(p["capsule"])["request_id"]==r and r not in decisions,"riferimento decisione non valido")
            decisions.add(r)
        elif k=="FEEDBACK":
            require(r in decisions and set(p)=={"outcome","recorded_at","trust"} and p["trust"]=="HUMAN_DECLARED_UNVERIFIED" and p["outcome"] in FEEDBACK and timestamp(p["recorded_at"]),"feedback non valido")
        else:raise ValueError("tipo evento non valido")
        head=hashobj({"sequence":seq,"kind":k,"request_id":r,"payload":p,"previous_hash":previous})
        require(stored==head,"catena esperienza non integra")
    return {"valid":True,"events":count,"head":head,"decisions":len(decisions)}
def append(db,kind,r,p):
    db.execute("BEGIN IMMEDIATE")
    try:
        v=verify(db);seq=v["events"]+1
        if kind=="CAPSULE":require(db.execute("SELECT 1 FROM events WHERE kind='CAPSULE' AND request_id=?",(r,)).fetchone() is None,"capsula gia registrata")
        else:require(db.execute("SELECT 1 FROM events WHERE kind='CAPSULE' AND request_id=?",(r,)).fetchone() is not None,"decisione non archiviata")
        prev=v["head"];h=hashobj({"sequence":seq,"kind":kind,"request_id":r,"payload":p,"previous_hash":prev})
        db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",(seq,kind,r,canonical(p),prev,h))
        db.commit()
    except BaseException:db.rollback();raise
    return verify(db)
def main(argv=None):
    p=argparse.ArgumentParser(description="Archivio esperienza Hub separato: dichiarazioni, non autenticazione del motore.")
    p.add_argument("--db",type=Path,required=True,help="File SQLite NUOVO e privato (non usare l'audit RC4 o l'archivio storico)")
    sub=p.add_subparsers(dest="action",required=True)
    imp=sub.add_parser("import");imp.add_argument("capsule",type=Path)
    sub.add_parser("verify")
    fb=sub.add_parser("feedback");fb.add_argument("request_id");fb.add_argument("outcome",choices=sorted(FEEDBACK))
    a=p.parse_args(argv);os.umask(0o077)
    try:
        if a.action=="import":
            env=load(a.capsule);r=validate(env)["request_id"]
            with open_archive(a.db,create=True) as db:o=append(db,"CAPSULE",r,{"capsule":env,"trust":"DECLARED_NOT_AUTHENTICATED"})
        elif a.action=="feedback":
            require(uuid(a.request_id),"ID richiesta non valido")
            require(a.db.exists(),"archivio non esiste")
            with open_archive(a.db,create=True) as db:o=append(db,"FEEDBACK",a.request_id,{"outcome":a.outcome,"recorded_at":dt.datetime.now(dt.timezone.utc).isoformat(),"trust":"HUMAN_DECLARED_UNVERIFIED"})
        else:
            with open_archive(a.db) as db:o=verify(db)
        print(json.dumps(o,sort_keys=True));return 0
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error,UnicodeError) as e:
        print("RIFIUTATO: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
