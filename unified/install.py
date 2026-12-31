"""Transactional PENSAI UNIFICATO 1.0 pilot overlay; never modifies RC4 code/audit."""
import argparse,fcntl,hashlib,importlib.util,json,os,stat,sys,tarfile
from pathlib import Path
UI="operational/pensai_app/ui.html"
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(x):return hashlib.sha256(x).hexdigest()
def regular(p):
    require(p.is_file() and not p.is_symlink(),"File non regolare: "+p.name);return p
def directory(p):
    require(p.is_dir() and not p.is_symlink(),"Directory non regolare: "+p.name);return p
def digest(p):return sha(regular(p).read_bytes())
def source_payload(src):
    src=src.absolute();require(src.resolve()==src,"Sorgente con link")
    pins=json.loads(regular(src/"unified/payload.json").read_bytes())
    require(pins["format"]=="PENSAI_UNIFIED_PAYLOAD_1.0","Manifesto errato")
    result={}
    for rel,h in pins["files"].items():
        p=src/rel;require(p.resolve()==p and p.is_relative_to(src),"Percorso sorgente non valido")
        raw=regular(p).read_bytes();require(sha(raw)==h,"Payload non coincidente: "+rel);result[rel]=raw
    helper=src/"hardening/install.py"
    require("hardening/install.py" in result and "unified/ui.html" in result,"Payload incompleto")
    spec=importlib.util.spec_from_file_location("frozen_hardening",helper)
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    return result,h
def private_dir(p):
    if not p.exists() and not p.is_symlink():p.mkdir(mode=0o700)
    directory(p);st=p.stat();require(st.st_uid==os.getuid() and stat.S_IMODE(st.st_mode)==0o700,"Cartella non privata: "+p.name)
    return p
def stage_tools(dest,result,h):
    root=private_dir(dest/"tools")
    for rel,raw in result.items():
        if rel in ("hardening/install.py","unified/ui.html"):continue
        p=root/rel;parent=root
        for part in Path(rel).parts[:-1]:parent=private_dir(parent/part)
        if p.exists() or p.is_symlink():require(digest(p)==sha(raw),"Sidecar modificato: "+rel)
        else:h.exclusive(p,raw)
def operate(root,source,port,check=False,restore=False):
    root=root.absolute();directory(root);data=directory(root/"data")
    require(root.resolve()==root and data.stat().st_uid==os.getuid() and root.stat().st_uid==os.getuid(),"Installazione non di proprietà dell'utente")
    result,h=source_payload(source)
    manifest,dirs=h.package_manifest(root)
    require(digest(data/"rc4-ui-original.html")==manifest[UI],"Backup originale RC4 diverso")
    known={manifest[UI],*h.LEGACY_UI.values(),h.PINS["connect/ui.html"],h.PINS["hub/ui.html"]}
    new=result["unified/ui.html"];new_hash=sha(new);ui=root/UI;prior=regular(ui).read_bytes();old_hash=sha(prior)
    require(old_hash in known|{new_hash},"Interfaccia corrente sconosciuta")
    caches=h.verify_engine(root,manifest,dirs);before=h.runtime(port,old_hash)
    if check:return {"valid":True,"mode":"CHECK_ONLY","cache_verified":caches,"current_ui":old_hash,"target_ui":new_hash,"audit":before}
    dest=private_dir(data/"unified-1.0")
    fd=os.open(dest/"installer.lock",os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(fd,"rb") as lock:
        require(stat.S_ISREG(os.fstat(lock.fileno()).st_mode),"Lock non regolare");fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(digest(ui)==old_hash and h.runtime(port,old_hash)==before,"UI o audit cambiati durante verifica")
        backup=dest/"previous-ui.html"
        if restore:
            wanted=regular(backup).read_bytes();require(sha(wanted) in known and old_hash in {new_hash,sha(wanted)},"Backup o target incoerenti")
        else:
            if not backup.exists() and not backup.is_symlink():
                require(old_hash in known,"Backup precedente mancante");h.exclusive(backup,prior)
            b=digest(backup);require(b in known and old_hash in {b,new_hash},"Backup o target incoerenti")
            stage_tools(dest,result,h);wanted=new
        touched=False
        try:
            if wanted!=prior:h.replace_ui(ui,wanted,dest);touched=True
            h.verify_engine(root,manifest,dirs)
            require(digest(ui)==sha(wanted),"UI su disco non coincide")
            after=h.runtime(port,sha(wanted));require(after==before,"Audit cambiato: non rimuovere eventi")
        except BaseException:
            if touched:
                h.replace_ui(ui,prior,dest)
                require(digest(ui)==old_hash,"Rollback UI fallito")
                print("Rollback UI: ripristinata l'interfaccia precedente; audit non modificato dall'installer.",file=sys.stderr)
            raise
        return {"valid":True,"mode":"RESTORED" if restore else "INSTALLED_PILOT","current_ui":sha(wanted),"audit":after,"cache_verified":caches}
def main(argv=None):
    os.umask(0o077);sys.dont_write_bytecode=True
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.home()/"TUTTO/001-PENSAI/PENSAI-RC4-operativo")
    p.add_argument("--source",type=Path,default=Path(__file__).resolve().parent.parent)
    p.add_argument("--port",type=int,default=8766)
    p.add_argument("--check",action="store_true");p.add_argument("--maintenance",action="store_true");p.add_argument("--restore",action="store_true")
    a=p.parse_args(argv)
    try:
        require(os.getuid()!=0,"Non eseguire con sudo")
        require(1<=a.port<=65535 and (a.check or a.maintenance) and not(a.check and a.restore),"Richiesta --check o --maintenance con valutazioni sospese")
        print(json.dumps(operate(a.root,a.source,a.port,a.check,a.restore),sort_keys=True));return 0
    except (ValueError,OSError,RuntimeError,tarfile.TarError,KeyError,TypeError) as e:
        print("RIFIUTATO: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
