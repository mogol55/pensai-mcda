#!/usr/bin/env python3
"""PENSAI 0.2.2: reversible local UI upgrade, never elevates privileges."""
import argparse,fcntl,hashlib,importlib.util,importlib._bootstrap_external as bytecode
import json,os,re,stat,sys,tarfile,tempfile,urllib.request
from pathlib import Path
PACKAGE_SHA="2ec162ea03857bfa14815f7c5d3ce21f9aa6d13a76c47fc52090b74445dc31cd"
UI="operational/pensai_app/ui.html"
LEGACY_UI={
 "connect-hardening-0.2.1":"6d927c7ea71ea8fe395a5c050a61d81a3d6fa13cc44b34531305975ffb1ea0a6",
 "hub-hardening-0.2.1":"dc77788534117c6ab1c3ca01b16bafa5f036ee87da90d1fba346f05e022d0053",
 "studio":"9e2f923bfdbc901d0f62cc07ef6de5f437ba4e71a2bfc701ce8bd40b67610538",
 "connect":"7a8409e34070b1234daed835d75b746aec55b64750a04d61e8a02a80970fd65c",
 "hub":"c0e25aea027dffbeb4c7972a19aea5bd48550662f9f06269e9c5f15aadc50404",
}
PINS = {"connect/archive.py": "46237688486b5ede4b0a74d515ded82b13c6e9545dedc1dc4d329a666532d976", "connect/ui.html": "7c3d593ea86faddde0e5ba4ea46200d54b0d6671ea951a73a31243b11d697d43", "hub/archive.py": "dd1b7f4ba65c400eba9179d1198905bda569048abce904646083c6a6f7160e79", "hub/browser_bridge.py": "bc2febe22b1878b3f5066cb57f127ba138fbf51063b25a8acbf47b3dc1910c4c", "hub/history.py": "445bf2fe46bad3d96e9c5cb60c430bf34ebdca23b98620833272062809f46a84", "hub/ui.html": "8d28e5d93a0bdadb535561a93e3e1bb687f1f3b4030326d6c7d8c0496cf783d9"}  # PAYLOAD_PINS
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def regular(p):
    require(not p.is_symlink() and p.is_file(),f"file regolare richiesto: {p.name}")
    return p
def directory(p):
    require(not p.is_symlink() and p.is_dir(),f"directory regolare richiesta: {p.name}")
    return p
def digest(p):
    with regular(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def package_manifest(root):
    package=regular(root/"pensai.tar.gz")
    require(digest(package)==PACKAGE_SHA,"pacchetto congelato RC4 non coincidente")
    with tarfile.open(package,"r:gz") as t:
        with t.extractfile("./SHA256SUMS") as f:raw=f.read().decode("ascii")
        dirs={m.name.removeprefix("./").rstrip("/") for m in t if m.isdir()}
    manifest={}
    for line in raw.splitlines():
        m=re.fullmatch(r"([a-f0-9]{64})  \./(.+)",line)
        require(m is not None,"manifest non valido")
        require(m[2] not in manifest and ".." not in Path(m[2]).parts and not Path(m[2]).is_absolute(),"manifest non valido")
        manifest[m[2]]=m[1]
    require(UI in manifest,"UI originale non nel manifest")
    return manifest,dirs
def verify_cache(path,root,manifest):
    # Never deserialize untrusted bytecode. Accept only reproducible timestamp
    # caches of a pinned source, for this interpreter and this exact path.
    require(path.parent.name=="__pycache__","file extra non ammesso")
    try:src=Path(importlib.util.source_from_cache(str(path)))
    except ValueError:raise ValueError(f"cache non riconosciuta: {path.relative_to(root)}") from None
    require(src.relative_to(root).as_posix() in manifest and src.suffix==".py","cache senza sorgente congelata")
    require(path==Path(importlib.util.cache_from_source(str(src),optimization="")),"cache di interprete/ottimizzazione diversa")
    require(digest(src)==manifest[src.relative_to(root).as_posix()],"sorgente cache modificata")
    st=src.stat()
    expected=bytecode._code_to_timestamp_pyc(compile(src.read_bytes(),str(src),"exec",dont_inherit=True,optimize=0),int(st.st_mtime),st.st_size)
    require(path.stat().st_size==len(expected) and regular(path).read_bytes()==expected,f"cache diversa: {path.relative_to(root)} (verificare a server fermo)")
def verify_engine(root,manifest,dirs):
    op=directory(root/"operational")
    # Walk first, so a symlink ancestor cannot redirect manifest checks.
    caches=0
    def walk_error(e):raise e
    for current,subdirs,files in os.walk(op,followlinks=False,onerror=walk_error):
        cur=Path(current)
        for n in subdirs:
            p=directory(cur/n);rel=p.relative_to(root).as_posix()
            require(rel in dirs or (n=="__pycache__" and any(Path(k).parent==cur.relative_to(root) and k.endswith(".py") for k in manifest)),f"directory extra: {rel}")
        for n in files:
            p=regular(cur/n);rel=p.relative_to(root).as_posix()
            if rel not in manifest:verify_cache(p,root,manifest);caches+=1
    for rel,h in manifest.items():
        p=root/rel
        require(not p.is_symlink(),f"link nel pacchetto: {rel}")
        if rel!=UI:require(digest(p)==h,f"file RC4 modificato: {rel}")
        else:regular(p)
    return caches
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("redirect HTTP non ammesso")
def runtime(port,ui_hash):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def get(path,maxsize=2**20):
        with opener.open(f"http://127.0.0.1:{port}"+path,timeout=10) as r:
            require(r.status==200,"HTTP non valido");data=r.read(maxsize+1)
            require(len(data)<=maxsize,"risposta troppo grande");return data
    h=json.loads(get("/health"));require(h.get("status")=="alive" and h.get("software_version")=="0.2.0rc4","RC4 non attivo")
    require(sha(get("/"))==ui_hash,"UI servita diversa dalla UI su disco")
    a=json.loads(get("/v2/audit/verify"));require(a.get("valid") is True,"audit RC4 non valido")
    return a
def payload(source):
    result={}
    for rel,h in PINS.items():
        p=regular(source/rel);raw=p.read_bytes()
        require(sha(raw)==h,f"payload non coincidente: {rel}")
        result[rel]=raw
    return result
def exclusive(path,raw):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
def replace_ui(ui,raw,stage):
    mode=stat.S_IMODE(ui.stat().st_mode)
    fd,name=tempfile.mkstemp(prefix=".ui-",dir=stage)
    try:
        with os.fdopen(fd,"wb") as f:
            os.fchmod(f.fileno(),mode);f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(name,ui)
    finally:
        if os.path.exists(name):os.unlink(name)
def operate(root,source,target,port,restore=False,check=False):
    root=root.absolute();directory(root);data=directory(root/"data")
    require(root.resolve()==root,"percorso di installazione con link simbolici non ammesso")
    require(data.stat().st_uid==os.getuid(),"cartella data non dell'utente corrente")
    manifest,dirs=package_manifest(root)
    known=set(LEGACY_UI.values())|{manifest[UI],PINS["connect/ui.html"],PINS["hub/ui.html"]}
    require(digest(data/"rc4-ui-original.html")==manifest[UI],"backup originale RC4 non coincidente")
    raw=payload(source)
    ui=root/UI;prior=regular(ui).read_bytes();prior_hash=sha(prior)
    require(prior_hash in known,"UI corrente sconosciuta")
    caches=verify_engine(root,manifest,dirs)
    before=runtime(port,prior_hash)
    if check:return {"valid":True,"cache_verified":caches,"current_ui":prior_hash,"audit":before}
    dest=data/"hardening-0.2.2"
    if not dest.exists() and not dest.is_symlink():dest.mkdir(mode=0o700)
    directory(dest);require(dest.stat().st_uid==os.getuid() and stat.S_IMODE(dest.stat().st_mode)==0o700,"cartella hardening non privata")
    lockfd=os.open(dest/"installer.lock",os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(lockfd,"rb") as lock:
        require(stat.S_ISREG(os.fstat(lock.fileno()).st_mode),"lock non regolare")
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        require(digest(ui)==prior_hash,"UI cambiata durante la verifica iniziale")
        require(runtime(port,prior_hash)==before,"audit cambiato prima del cambio UI")
        backup=dest/"previous-ui.html"
        new_hash=PINS[f"{target}/ui.html"]
        legacy=known-{PINS["connect/ui.html"],PINS["hub/ui.html"]}
        if restore:
            wanted=regular(backup).read_bytes();require(sha(wanted) in legacy,"backup hardening non valido")
            require(prior_hash in {new_hash,sha(wanted)},"UI diversa dal target o dal backup")
        else:
            wanted=raw[f"{target}/ui.html"]
            if not backup.exists() and not backup.is_symlink():
                require(prior_hash in legacy,"backup precedente mancante")
                exclusive(backup,prior)
            b_hash=digest(backup)
            require(b_hash in legacy and prior_hash in {b_hash,new_hash},"backup o target incoerenti; ripristinare prima")
            for rel,name in {"connect/archive.py":"archive-connect.py","hub/archive.py":"archive-hub.py","hub/history.py":"history.py","hub/browser_bridge.py":"browser_bridge.py"}.items():
                p=dest/name
                if p.exists() or p.is_symlink():require(digest(p)==PINS[rel],f"sidecar diverso: {name}")
                else:exclusive(p,raw[rel])
        swapped=False
        try:
            if prior!=wanted:replace_ui(ui,wanted,dest);swapped=True
            verify_engine(root,manifest,dirs)
            require(digest(ui)==sha(wanted),"UI su disco non coincidente")
            after=runtime(port,sha(wanted))
            require(after==before,"audit cambiato durante la manutenzione; nessun evento rimosso")
        except BaseException:
            if swapped:
                replace_ui(ui,prior,dest)
                print("Rollback UI: ripristinata la versione precedente; audit non modificato dall'installer.",file=sys.stderr)
            raise
        return {"valid":True,"cache_verified":caches,"current_ui":sha(wanted),"audit":after,"restored":restore}
def main(argv=None):
    os.umask(0o077)
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=Path.home()/"TUTTO/001-PENSAI/PENSAI-RC4-operativo")
    p.add_argument("--source",type=Path,default=Path(__file__).resolve().parent.parent)
    p.add_argument("--port",type=int,default=8766)
    p.add_argument("--target",choices=["connect","hub"],required=True)
    p.add_argument("--restore",action="store_true")
    p.add_argument("--check",action="store_true",help="Solo verifica in lettura")
    p.add_argument("--maintenance",action="store_true",help="Conferma finestra senza valutazioni concorrenti")
    a=p.parse_args(argv)
    try:
        require(os.getuid()!=0,"eseguire come utente normale, mai sudo")
        require(1<=a.port<=65535,"porta non valida")
        require(a.check or a.maintenance,"richiesta conferma --maintenance; sospendere le valutazioni")
        require(not(a.check and a.restore),"--check e --restore incompatibili")
        out=operate(a.root,a.source,a.target,a.port,a.restore,a.check)
        print(json.dumps(out,sort_keys=True));return 0
    except (ValueError,OSError,RuntimeError,tarfile.TarError) as e:
        print("RIFIUTATO: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
