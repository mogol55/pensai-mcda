"""Read-only, bounded corpus triage. No documents executed, no source URL fetched.
Default output contains only aggregate statistics, not filenames, content or per-file hashes.
"""
import argparse,collections,hashlib,json,os,re,stat
from pathlib import Path
TEXT={".md",".txt",".json",".html",".csv",".xml",".rst",".yaml",".yml"}
OFFICE={".pdf",".docx",".odt",".epub",".xlsx",".pptx"}
ARCHIVE={".zip",".7z",".rar",".tar",".gz",".xz",".bz2"}
SKIP={".git","node_modules","__pycache__",".venv","venv","target","dist","build","$RECYCLE.BIN","System Volume Information","999-cestino","Cestino","NON TOCCARE"}
LIMIT=2*1024*1024
PATTERNS={
 "personal_email":re.compile(r"[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}",re.ASCII),
 "possible_personal_id":re.compile(r"\b(?:[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]|IT\d{2}[A-Z]\d{10}[A-Z0-9]{12})\b",re.I),
 "possible_secret":re.compile(r"(?i)(?:api[_ -]?key|password|secret|access[_ -]?token|authorization)\s*[:=]\s*['\"]?[^\s'\"]{6,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"),
 "rights_reference":re.compile(r"\bcopyright\b|\blicen[cs][ea]\b|all rights reserved|tutti i diritti riservati",re.I),
 "source_reference":re.compile(r"https?://[^\s<>\"]+|\bdoi:\s*10\.\d{4,9}/",re.I),
 "active_markup":re.compile(r"<\s*(?:script|iframe|object|embed)\b|<!DOCTYPE[^>]*\b(?:SYSTEM|PUBLIC)\b",re.I)
}
def pairs(items):
 out={}
 for k,v in items:
  if k in out:raise ValueError("duplicate key")
  out[k]=v
 return out
def invalid_constant(_):raise ValueError("nonfinite")
def inspect_bytes(data,suffix):
 digest=hashlib.sha256(data).hexdigest()
 try:t=data.decode("utf-8-sig",errors="strict")
 except UnicodeError:return {"sha256":digest,"flags":["encoding_unknown"],"status":"QUARANTINE"}
 flags=[k for k,p in PATTERNS.items() if p.search(t)]
 if "\x00" in t:flags.append("binary_or_nul")
 if suffix==".json":
  try:json.loads(t,object_pairs_hook=pairs,parse_constant=invalid_constant)
  except (ValueError,RecursionError):flags.append("json_invalid")
 # Presence is an indicator, not proof of risk or validation.
 blocking={"personal_email","possible_personal_id","possible_secret","active_markup","encoding_unknown","binary_or_nul","json_invalid"}
 return {"sha256":digest,"flags":flags,"status":"QUARANTINE" if blocking.intersection(flags) else "EDITORIAL_REVIEW_REQUIRED"}
def scan(root,private_index=None):
 root=Path(root)
 if root.is_symlink() or not root.is_dir():raise ValueError("existing non-symlink root required")
 counts=collections.Counter();flags=collections.Counter();categories=collections.Counter();hashes=collections.Counter()
 sizes=0;skips=0;read_bytes=0
 def onerror(_):
  nonlocal skips
  skips+=1
 def write_record(record):
  if private_index is not None:private_index.write(json.dumps(record,ensure_ascii=True,separators=(",",":"))+"\n")
 for parent,dirs,names in os.walk(root,followlinks=False,onerror=onerror):
  retained=[]
  for d in dirs:
   if d.startswith(".") or d in SKIP or (Path(parent)/d).is_symlink():skips+=1
   else:retained.append(d)
  dirs[:]=sorted(retained)
  for n in sorted(names):
   p=Path(parent)/n
   try:
    info=p.lstat()
    if not stat.S_ISREG(info.st_mode) or n.startswith("."):skips+=1;continue
   except OSError:skips+=1;continue
   suffix=p.suffix.lower();sizes+=info.st_size
   category="text" if suffix in TEXT else "office" if suffix in OFFICE else "archive" if suffix in ARCHIVE else "other"
   categories[category]+=1;record={"path":str(p.relative_to(root)),"size":info.st_size,"category":category,"status":"METADATA_ONLY","flags":[]}
   if category=="text":
    if info.st_size>LIMIT:record["status"]="SIZE_LIMIT_REVIEW"
    else:
     try:
      # No symlink follow, no special file, bounded read, validate same inode/stat before and after.
      fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
      with os.fdopen(fd,"rb") as f:
       before=os.fstat(f.fileno())
       if not stat.S_ISREG(before.st_mode) or (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns):raise OSError("changed")
       data=f.read(LIMIT+1);after=os.fstat(f.fileno())
      if len(data)!=info.st_size or len(data)>LIMIT or (after.st_size,after.st_mtime_ns)!=(before.st_size,before.st_mtime_ns):raise OSError("changed")
      read_bytes+=len(data);record.update(inspect_bytes(data,suffix));hashes[record["sha256"]]+=1
     except OSError:record["status"]="READ_ERROR_OR_CHANGED"
   counts[record["status"]]+=1;flags.update(record["flags"]);write_record(record)
 return {"format":"PENSAI_SAPIENS_TRIAGE_1.0","files":sum(counts.values()),"bytes":sizes,"skipped":skips,"categories":dict(sorted(categories.items())),"statuses":dict(sorted(counts.items())),"flags":dict(sorted(flags.items())),"text_read_bytes":read_bytes,"hashed_text_files":sum(hashes.values()),"distinct_text_hashes":len(hashes),"duplicate_text_copies":sum(hashes.values())-len(hashes),"max_text_bytes":LIMIT,"validated_knowledge":0,"publication":"BLOCKED_PENDING_EDITORIAL_REVIEW"}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("--private-review-index",type=Path,help="explicit new local JSONL outside the scanned root; contains private relative paths, hashes and flags, never publish")
 a=p.parse_args()
 if a.private_review_index:
  target=a.private_review_index.resolve();root=a.root.resolve()
  if target==root or root in target.parents:raise SystemExit("index must be outside scanned root")
  fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
  with os.fdopen(fd,"w",encoding="utf-8") as f:out=scan(a.root,f)
 else:out=scan(a.root)
 print(json.dumps(out,indent=2,sort_keys=True))
if __name__=="__main__":main()
