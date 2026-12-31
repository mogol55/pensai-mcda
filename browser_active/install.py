"""Install a private, versioned desktop launcher without changing PENSAI or the OS."""
import argparse
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

VERSION="1.0.0b4"
def private_dir(p):
    p.mkdir(mode=0o700,parents=True,exist_ok=True)
    s=p.lstat()
    if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
        raise OSError("Directory Browser non privata: "+str(p))
    return p

def quoted(path):
    value=str(path)
    if any(c in value for c in "\n\r\x00%"):raise ValueError("Percorso non supportato")
    return '"'+value.replace("\\","\\\\").replace('"','\\"').replace('$','\\$').replace('`','\\`')+'"'

def install(home,source,python):
    home=home.resolve();source=source.resolve()
    data=private_dir(home/".local/share/pensai-browser-1.0-beta4")
    target=data/VERSION;apps=home/".local/share/applications"
    apps.mkdir(parents=True,exist_ok=True)
    if apps.is_symlink() or not apps.is_dir() or apps.stat().st_uid!=os.getuid():raise OSError("Cartella applicazioni non sicura")
    launcher=apps/"pensai-browser-1.0-beta4.desktop"
    if target.exists() or target.is_symlink() or launcher.exists() or launcher.is_symlink():raise FileExistsError("Versione o launcher già presenti; nessuna sovrascrittura")
    files=("browser.py","render.py","resources.py","decoders.py","styles.py","engine.py","jsbox.py","domlab.py","sessions.py","streaming.py","hls.py","dash.py","policy.py","parserbox.py","confinement.py","pngsafe.py","README.md","SECURITY_AUDIT.md","INDEPENDENT_REVIEW.md","audit_dependencies.py")
    for name in files:
        p=source/name
        if p.is_symlink() or not p.is_file():raise OSError("File sorgente mancante: "+name)
    work=Path(tempfile.mkdtemp(prefix=".install-",dir=data))
    created=False;launcher_created=False
    try:
        for name in files:
            shutil.copyfile(source/name,work/name);(work/name).chmod(0o600)
        target.mkdir(mode=0o700);created=True
        for name in files:os.rename(work/name,target/name)
        line="[Desktop Entry]\nType=Application\nName=PENSAI Browser 1.0 Beta 4\nComment=Browser documentale autonomo\nExec="+quoted(python)+" "+quoted(target/"browser.py")+"\nIcon=web-browser\nTerminal=false\nCategories=Network;\nStartupNotify=true\n"
        fd=os.open(launcher,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        launcher_created=True
        with os.fdopen(fd,"w") as f:f.write(line);f.flush();os.fsync(f.fileno())
    except BaseException:
        if launcher_created:launcher.unlink(missing_ok=True)
        if created:shutil.rmtree(target)
        raise
    finally:
        shutil.rmtree(work)
    return target,launcher

def main():
    os.umask(0o077)
    if os.getuid()==0:raise SystemExit("Non usare sudo")
    import tkinter
    import PIL
    for tool in ("pdftotext","pdftoppm","ffplay"):
        if not shutil.which(tool):raise SystemExit("Dipendenza non disponibile: "+tool)
    from jsbox import run
    if run("1+1")!="2":raise SystemExit("Sandbox JavaScript non verificata")
    from confinement import selftest
    selftest()
    from parserbox import parse
    if not parse("<p>fixture</p>","https://example.org/")[1]:raise SystemExit("Sandbox renderer non verificata")
    target,launcher=install(Path.home(),Path(__file__).parent,Path(sys.executable))
    print("PENSAI_BROWSER_INSTALLATO",target);print("MENU",launcher)
    print("Avvio:",sys.executable,target/"browser.py")
if __name__=="__main__":main()
