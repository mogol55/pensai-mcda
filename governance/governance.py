"""Offline governance register. This program never grants compliance or authorization."""
import argparse, datetime as dt, hashlib, json, os, re, subprocess, sys
from pathlib import Path
HERE=Path(__file__).parent
BASELINE="7c75028f3573a9c05a45339bdabc0e31aed3abba"
FORMAT="PENSAI_GOVERNANCE_DOSSIER_1.0"
HEX64=re.compile(r"[0-9a-f]{64}\Z")
ROLES={"OWNER","LEGAL","PRIVACY","RISK","SECURITY","DATA","ENGINEERING","TRAINING","ASSURANCE"}
DISPOSITIONS={"OPEN","IN_PROGRESS","REVIEW_DECLARED","NOT_APPLICABLE_DECLARED"}
CLASSES={"UNKNOWN","NOT_AI_DECLARED","NON_HIGH_RISK_DECLARED","HIGH_RISK_DECLARED","PROHIBITED_DECLARED"}
MAX_BYTES=250_000
def need(test,msg):
    if not test:raise ValueError(msg)
def exact(o,keys):
    need(type(o) is dict and set(o)==set(keys.split()),"Contratto non valido")
def sha(s):return hashlib.sha256(s).hexdigest()
def digest(s):return isinstance(s,str) and HEX64.fullmatch(s) is not None
def date(s):
    if not isinstance(s,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",s):return False
    try:dt.date.fromisoformat(s);return True
    except ValueError:return False
def parse(raw):
    need(len(raw)<=MAX_BYTES,"File troppo grande")
    def pairs(xs):
        d={}
        for k,v in xs:
            need(k not in d,"Chiave duplicata");d[k]=v
        return d
    def constant(_):raise ValueError("Costante JSON non valida")
    try:return json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=constant)
    except (RecursionError,UnicodeError) as e:raise ValueError("JSON non valido") from e
def read(path):
    need(path.is_file() and not path.is_symlink(),"File non regolare")
    with path.open("rb") as f:return f.read(MAX_BYTES+1)
def resources():
    docs=[read(HERE/p) for p in ("catalog.json","evidence.json","risks.json")]
    catalog,evidence,risks=map(parse,docs)
    need(catalog["format"]=="PENSAI_GOVERNANCE_CATALOG_1.0" and evidence["baseline"]==BASELINE and risks["status"]=="PROPOSED_NOT_ASSESSED","Risorse non allineate")
    controls={x["id"]:x for x in catalog["controls"]};pins={x["id"]:x for x in evidence["evidence"]};rs={x["id"]:x for x in risks["risks"]}
    need(len(controls)==len(catalog["controls"]) and len(pins)==len(evidence["evidence"]) and len(rs)==len(risks["risks"]),"ID duplicati")
    for x in controls.values():
        need(x["role"] in ROLES and x["baseline"] in {"TECHNICAL","PARTIAL","OPEN"} and set(x["evidence"])<=pins.keys() and bool(x["references"]) and (x["baseline"]=="OPEN" or bool(x["evidence"])),"Matrice non valida")
    for x in rs.values():need(x["role"] in ROLES and bool(x["controls"]) and set(x["controls"])<=controls.keys(),"Rischio non valido")
    for x in pins.values():need(x["ref"]==BASELINE and re.fullmatch(r"[a-f0-9]{40}",x["blob"]) and re.fullmatch(r"[A-Za-z0-9._/-]+",x["path"]) and not x["path"].startswith("/") and ".." not in x["path"].split("/"),"Pin non valido")
    return controls,pins,rs,sha(b"\0".join(docs))
def verify_repository(repo,pins):
    def git(*args):
        return subprocess.check_output(["git","-C",str(repo),*args],stderr=subprocess.DEVNULL,text=True,timeout=10).strip()
    for p in pins.values():
        need(git("rev-parse",p["ref"]+":"+p["path"])==p["blob"],"Identità Git diversa: "+p["id"])
        need(git("rev-parse","HEAD:"+p["path"])==p["blob"],"HEAD diverso: "+p["id"])
        path=repo/p["path"]
        need(path.is_file() and not path.is_symlink(),"File di lavoro assente: "+p["id"])
        need(git("hash-object","--no-filters","--",p["path"])==p["blob"],"File di lavoro diverso: "+p["id"])
    return "PINNED_GIT_BLOBS_MATCH"
def template(controls,risks,identity):
    return {"format":FORMAT,"register_sha256":identity,"scope":"LOCAL_SYNTHETIC_PILOT_ONLY","classification":"UNKNOWN","classification_ref":None,"claims":[{"control_id":k,"disposition":"OPEN","artifact_sha256":None,"review_role":None,"review_date":None} for k in sorted(controls)],"risks":[{"risk_id":k,"severity":None,"likelihood":None,"residual_severity":None,"residual_likelihood":None,"treatment":"UNASSESSED","artifact_sha256":None} for k in sorted(risks)]}
def assess(d,controls,risks,identity,repo_status="NOT_CHECKED"):
    exact(d,"format register_sha256 scope classification classification_ref claims risks")
    need(d["format"]==FORMAT and d["register_sha256"]==identity and d["scope"]=="LOCAL_SYNTHETIC_PILOT_ONLY","Versione o perimetro non supportato")
    c=d["classification"];need(isinstance(c,str) and c in CLASSES,"Classificazione non valida")
    need(d["classification_ref"] is None if c=="UNKNOWN" else digest(d["classification_ref"]),"Classificazione senza riferimento")
    need(type(d["claims"]) is list and len(d["claims"])==len(controls),"Registro controlli incompleto")
    need(type(d["risks"]) is list and len(d["risks"])==len(risks),"Registro rischi incompleto")
    seen=set();counts={k:0 for k in sorted(DISPOSITIONS)};out=[]
    for x in d["claims"]:
        exact(x,"control_id disposition artifact_sha256 review_role review_date")
        k=x["control_id"];s=x["disposition"];need(isinstance(k,str) and k in controls and k not in seen and isinstance(s,str) and s in DISPOSITIONS,"Controllo non valido o duplicato")
        seen.add(k);counts[s]+=1
        if s in {"REVIEW_DECLARED","NOT_APPLICABLE_DECLARED"}:
            rr=x["review_role"];need(digest(x["artifact_sha256"]) and isinstance(rr,str) and rr in {"LEGAL","PRIVACY","ASSURANCE"} and rr!=controls[k]["role"] and date(x["review_date"]),"Riesame dichiarato incompleto o ruolo non separato")
            if s=="NOT_APPLICABLE_DECLARED":need(rr=="LEGAL" or rr=="PRIVACY","Non applicabilità richiede ruolo competente")
        elif s=="OPEN":need(x["artifact_sha256"] is None and x["review_role"] is None and x["review_date"] is None,"Controllo aperto incoerente")
        else:need((x["artifact_sha256"] is None or digest(x["artifact_sha256"])) and x["review_role"] is None and x["review_date"] is None,"Riferimento non valido")
        out.append({"id":k,"baseline":controls[k]["baseline"],"disposition":s,"evidence_identity":"DECLARED_NOT_AUTHENTICATED" if x["artifact_sha256"] else "NONE"})
    seen=set();rout=[]
    for x in d["risks"]:
        exact(x,"risk_id severity likelihood residual_severity residual_likelihood treatment artifact_sha256")
        k=x["risk_id"];t=x["treatment"];need(isinstance(k,str) and k in risks and k not in seen and isinstance(t,str) and t in {"UNASSESSED","TREATMENT_PLANNED","REVIEW_DECLARED"},"Rischio non valido")
        seen.add(k);ratings=[x[k2] for k2 in ("severity","likelihood","residual_severity","residual_likelihood")]
        if t=="UNASSESSED":need(all(v is None for v in ratings) and x["artifact_sha256"] is None,"Rischio non valutato incoerente");res=None
        else:
            need(all(type(v) is int and 1<=v<=5 for v in ratings) and digest(x["artifact_sha256"]),"Stima ordinale o riferimento non valido")
            res=ratings[2]*ratings[3]
        rout.append({"id":k,"treatment":t,"residual_ordinal_product":res,"escalation":"UNASSESSED" if res is None else "HUMAN_REVIEW_REQUIRED" if res>=12 or ratings[2]>=4 else "HUMAN_REVIEW_STILL_REQUIRED"})
    return {"format":"PENSAI_GOVERNANCE_REPORT_1.0","register_sha256":identity,"scope":d["scope"],"classification_declared":c,"technical_evidence_identity":repo_status,"disposition_counts":counts,"controls":sorted(out,key=lambda x:x["id"]),"risks":sorted(rout,key=lambda x:x["id"]),"legal_conformity":"NOT_DETERMINED","certification":"NOT_CERTIFIED","release_status":"NO_AUTOMATED_RELEASE","execution_authorized":False,"human_review_required":True}
def write_new(path,x):
    payload=(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:f.write(payload)
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    t=sub.add_parser("template");t.add_argument("--out",type=Path,required=True)
    v=sub.add_parser("verify");v.add_argument("--repo",type=Path,required=True)
    a=sub.add_parser("assess");a.add_argument("--input",type=Path,required=True);a.add_argument("--out",type=Path,required=True);a.add_argument("--repo",type=Path)
    args=p.parse_args()
    try:
        controls,pins,rs,identity=resources()
        if args.action=="template":write_new(args.out,template(controls,rs,identity))
        elif args.action=="verify":print(verify_repository(args.repo,pins))
        else:
            status=verify_repository(args.repo,pins) if args.repo else "NOT_CHECKED"
            result=assess(parse(read(args.input)),controls,rs,identity,status);write_new(args.out,result)
            print(json.dumps({k:result[k] for k in ("disposition_counts","legal_conformity","release_status","execution_authorized")}))
    except (ValueError,OSError,KeyError,TypeError,subprocess.SubprocessError) as e:
        print("PENSAI GOVERNANCE: operazione rifiutata. Verificare contratto, percorso e integrità.",file=sys.stderr);return 2
    return 0
if __name__=="__main__":raise SystemExit(main())
