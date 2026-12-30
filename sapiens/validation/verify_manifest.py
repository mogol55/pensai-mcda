"""Compare a historical JSON manifest against a local archive, without publishing paths."""
import argparse,collections,hashlib,json,os,re,stat
from pathlib import Path,PurePosixPath
MAX_FILE=32*1024*1024
MAX_TOTAL=512*1024*1024
def valid_path(s):
 if not isinstance(s,str) or not s or len(s)>2048 or "\\" in s or "\x00" in s:return False
 p=PurePosixPath(s)
 return not p.is_absolute() and all(v not in ("",".","..") for v in s.split("/"))
def verify(manifest,root):
 root=Path(root)
 if root.is_symlink() or not root.is_dir():raise ValueError("archive root unavailable")
 data=json.loads(Path(manifest).read_text(encoding="utf-8"))
 rows=data["documents"]
 if not isinstance(rows,list) or len(rows)>100000 or data["document_count"]!=len(rows):raise ValueError("manifest count invalid")
 states=collections.Counter();seen=set();read=0
 for x in rows:
  if not isinstance(x,dict) or set(x)!={"path","suffix","size","sha256"} or not valid_path(x["path"]) or not isinstance(x["suffix"],str) or type(x["size"]) is not int or x["size"]<0 or not isinstance(x["sha256"],str) or not re.fullmatch("[0-9a-f]{64}",x["sha256"]) or x["path"] in seen:
   states["INVALID_RECORD"]+=1;continue
  seen.add(x["path"]);p=root
  try:
   for part in PurePosixPath(x["path"]).parts:
    p=p/part
    if p.is_symlink():raise OSError("symlink refused")
   info=p.lstat()
   if not stat.S_ISREG(info.st_mode):raise OSError("not regular")
  except FileNotFoundError:states["MISSING"]+=1;continue
  except OSError:states["UNSAFE_OR_UNREADABLE"]+=1;continue
  if info.st_size!=x["size"]:states["SIZE_MISMATCH"]+=1;continue
  if info.st_size>MAX_FILE or read+info.st_size>MAX_TOTAL:states["LIMIT_REVIEW"]+=1;continue
  try:
   fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
   with os.fdopen(fd,"rb") as f:
    before=os.fstat(f.fileno())
    if not stat.S_ISREG(before.st_mode) or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns):raise OSError("changed")
    h=hashlib.sha256();n=0
    while n<info.st_size:
     b=f.read(min(65536,info.st_size-n))
     if not b:break
     h.update(b);n+=len(b)
    after=os.fstat(f.fileno())
   read+=n
   if n!=info.st_size or (after.st_size,after.st_mtime_ns)!=(before.st_size,before.st_mtime_ns):raise OSError("changed")
   states["HASH_MATCH" if h.hexdigest()==x["sha256"] else "HASH_MISMATCH"]+=1
  except OSError:states["UNSAFE_OR_UNREADABLE"]+=1
 return {"format":"PENSAI_SAPIENS_MANIFEST_CHECK_1.0","records":len(rows),"statuses":dict(sorted(states.items())),"bytes_read":read,"knowledge_verified":0,"publication":"BLOCKED_PENDING_EDITORIAL_REVIEW"}
if __name__=="__main__":
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("manifest",type=Path);p.add_argument("archive",type=Path);a=p.parse_args()
 print(json.dumps(verify(a.manifest,a.archive),indent=2,sort_keys=True))
