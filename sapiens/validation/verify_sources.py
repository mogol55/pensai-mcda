"""Verify catalogue hashes and optional literal anchors using a private local path map.
Map: {id:{path:relative_path,anchors:[string,...]}}. Output never includes paths/text.
"""
import argparse,hashlib,json,os,stat
from pathlib import Path
from verify_manifest import valid_path
MAX_BYTES=4*1024*1024
def check(catalog, mapping, root):
 root=Path(root)
 if root.is_symlink() or not root.is_dir():raise ValueError("invalid root")
 entries=catalog["entries"];out=[]
 if len({x["id"] for x in entries})!=len(entries):raise ValueError("duplicate source")
 for x in entries:
  m=mapping.get(x["id"]);anchors=m.get("anchors",[]) if isinstance(m,dict) else []
  if not isinstance(anchors,list) or len(anchors)>20 or any(not isinstance(a,str) or not a or len(a)>500 for a in anchors):raise ValueError("invalid anchors")
  r={"id":x["id"],"status":"MISSING","anchor_count":len(anchors),"anchors_matched":0}
  if m is None:out.append(r);continue
  if set(m)!={"path","anchors"} or not valid_path(m["path"]):raise ValueError("invalid path map")
  try:
   p=root
   for part in m["path"].split("/"):
    p=p/part
    if p.is_symlink():raise OSError("symlink")
   info=p.lstat()
   if not stat.S_ISREG(info.st_mode) or info.st_size>MAX_BYTES:raise OSError("limit")
   fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
   with os.fdopen(fd,"rb") as f:
    before=os.fstat(f.fileno())
    if not stat.S_ISREG(before.st_mode) or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns):raise OSError("changed")
    b=f.read(MAX_BYTES+1);after=os.fstat(f.fileno())
   if len(b)!=info.st_size or (after.st_size,after.st_mtime_ns)!=(before.st_size,before.st_mtime_ns):raise OSError("changed")
   r["status"]="HASH_MATCH" if hashlib.sha256(b).hexdigest()==x["sha256"] else "HASH_MISMATCH"
   if r["status"]=="HASH_MATCH":
    t=b.decode("utf-8-sig",errors="strict")
    r["anchors_matched"]=sum(a.casefold() in t.casefold() for a in anchors)
  except FileNotFoundError:pass
  except (OSError,UnicodeError):r["status"]="UNREADABLE"
  out.append(r)
 return out
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("catalog",type=Path);p.add_argument("mapping",type=Path);p.add_argument("root",type=Path);a=p.parse_args()
 print(json.dumps(check(json.loads(a.catalog.read_text()),json.loads(a.mapping.read_text()),a.root),indent=2))
