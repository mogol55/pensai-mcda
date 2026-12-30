#!/usr/bin/env python3
"""Isolated launcher for the original PENSAI Browser 1.1.1, with system Chrome."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from urllib.parse import urlsplit
DEPS="browser-deps-1.51.0"
PINS=("playwright==1.51.0","pyee==12.1.1","greenlet==3.5.6","typing-extensions==4.16.0")
FILES={"__init__.py":"6d378d69628d0c6eba37c4b05d857ba7e7948f809850565cf24e4e0aa2fc7a70","policy.py":"8c299949c390be56d4e299a0165fece8c552709464a28cd2f2c5fe4e4c537381","browser.py":"613c5e29ac956ac402d501552c3703bae4becab7bea309deaeacc8f6f79625d0"}
def require(ok,msg):
 if not ok:raise ValueError(msg)
def verify_source(src):
 for name,digest in FILES.items():
  p=src/"pensai_browser"/name
  require(p.is_file() and not p.is_symlink() and hashlib.sha256(p.read_bytes()).hexdigest()==digest,"Sorgente Browser 1.1.1 diversa dal riferimento")
def check_url(raw):
 p=urlsplit(raw)
 require(p.scheme=="https" and p.hostname and not p.username and not p.password and not p.query and not p.fragment and p.port in (None,443) and re.fullmatch(r"[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+",p.hostname) and re.search(r"[a-zA-Z]",p.hostname.rsplit(".",1)[-1]),"Solo HTTPS pubblico esplicito, senza credenziali, query o frammenti")
 return raw
def clean_env(root):
 # No API credentials, proxy credentials, or personal browsing profile inherited.
 env={k:os.environ[k] for k in ("PATH","LANG","LC_ALL","SSL_CERT_FILE","SSL_CERT_DIR") if k in os.environ}
 return dict(env,HOME=str(root),XDG_CACHE_HOME=str(root/"cache"),PYTHONDONTWRITEBYTECODE="1",PIP_NO_CACHE_DIR="1",PIP_DISABLE_PIP_VERSION_CHECK="1")
def setup(root):
 target=root/DEPS
 require(not target.exists() and not target.is_symlink(),"Dipendenze già presenti; non sovrascrivo")
 with tempfile.TemporaryDirectory(prefix=".browser-install-",dir=root) as work:
  temp=Path(work)/"deps";env=clean_env(Path(work))
  subprocess.run([sys.executable,"-m","pip","--isolated","--no-input","--disable-pip-version-check","install","--target",str(temp),"--index-url","https://pypi.org/simple","--retries","1","--timeout","30",*PINS],env=env,check=True,timeout=240)
  require(not target.exists(),"Destinazione già esistente")
  temp.rename(target)
 print("Dipendenze Browser installate esclusivamente nella cartella Hub.")
def collect(root,src,url,out):
 verify_source(src);url=check_url(url)
 deps=root/DEPS;require(deps.is_dir() and not deps.is_symlink(),"Esegui prima setup")
 chrome=shutil.which("google-chrome");require(chrome,"Google Chrome non disponibile")
 require(not out.exists() and not out.is_symlink(),"Output già esistente")
 with tempfile.TemporaryDirectory(prefix="pensai-browser-") as work:
  t=Path(work);d=t/"pensai_browser";d.mkdir()
  for f in FILES:shutil.copyfile(src/"pensai_browser"/f,d/f)
  verify_source(t)
  env=clean_env(t);env["PYTHONPATH"]=str(deps)
  runner="""import json,sys,importlib.metadata
assert importlib.metadata.version("playwright")=="1.51.0"
import playwright.sync_api as pw
orig=pw.sync_playwright
class Wrapper:
 def __enter__(self):
  self.cm=orig();self.p=self.cm.__enter__();self.chromium=self.p.chromium
  original=self.chromium.launch
  self.chromium.launch=lambda **kw:original(executable_path=sys.argv[2],**kw)
  return self
 def __exit__(self,*args):return self.cm.__exit__(*args)
pw.sync_playwright=Wrapper
from pensai_browser.browser import collect
from pensai_browser.policy import Budget
r=collect([sys.argv[1]],budget=Budget(max_pages=1,max_chars=1500,max_links=0,timeout_ms=15000),javascript=False)
assert r["provider"]=="pensai-browser" and r["model"]=="chromium-readonly"
print(json.dumps(r,ensure_ascii=False))
"""
  p=subprocess.run([sys.executable,"-c",runner,url,chrome],cwd=t,env=env,text=True,capture_output=True,timeout=45)
  require(p.returncode==0,"Acquisizione non riuscita (dipendenze, Chrome o rete)")
  raw=json.loads(p.stdout);require(len(raw.get("evidence",[]))==1 and raw["evidence"][0].get("untrusted") is True,"Nessuna fonte acquisita o marcatura mancante")
  # Export only what the Hub consumes: discard excerpts, links, suggestions.
  e=raw["evidence"][0];result={"provider":"pensai-browser","model":"chromium-readonly","evidence":[{k:e[k] for k in ("kind","url","title","retrieved_at","http_status","untrusted")}]}
  fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2);f.write("\n")
  print("Fonte acquisita, non verificata. Importare il dossier manualmente in Hub.")
def main():
 os.umask(0o077);p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True);sub.add_parser("setup")
 c=sub.add_parser("collect");c.add_argument("--source",type=Path,required=True);c.add_argument("--url",required=True);c.add_argument("--out",type=Path,required=True)
 a=p.parse_args();root=Path(__file__).resolve().parent
 try:
  if a.action=="setup":setup(root)
  else:collect(root,a.source,a.url,a.out)
  return 0
 except (ValueError,OSError,subprocess.SubprocessError,json.JSONDecodeError) as e:
  print("RIFIUTATO: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
