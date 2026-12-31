"""Deterministic pilot pack from reviewed source; no data archives or native executable."""
import gzip,hashlib,io,json,sys,tarfile
from pathlib import Path
root=Path(__file__).resolve().parent.parent
manifest=json.loads((root/"unified/payload.json").read_text())
paths=sorted(set(manifest["files"])|{"unified/payload.json","unified/install.py","unified/README.md"})
out=Path(sys.argv[1])
with out.open("xb") as raw:
 with gzip.GzipFile(filename="",mode="wb",fileobj=raw,mtime=0) as zipped:
  with tarfile.open(fileobj=zipped,mode="w",format=tarfile.PAX_FORMAT) as tar:
   for rel in paths:
    p=root/rel;assert p.is_file() and not p.is_symlink()
    b=p.read_bytes()
    if rel in manifest["files"]:assert hashlib.sha256(b).hexdigest()==manifest["files"][rel],rel
    info=tarfile.TarInfo(rel);info.size=len(b);info.mtime=0;info.uid=0;info.gid=0;info.mode=0o600
    tar.addfile(info,io.BytesIO(b))
print(hashlib.sha256(out.read_bytes()).hexdigest(),out.name)
