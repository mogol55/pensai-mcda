#!/usr/bin/env python3
"""Read-only inventory of legacy PENSAI experience SQLite; never copies case content."""
from pathlib import Path
import argparse, datetime as dt, hashlib, json, os, re, sqlite3, stat, sys
TABLES={
 "decisions":("id","created_at","engine_version","input_json","output_json","output_hash"),
 "evidence":("id","decision_id","source_url","source_title","acquired_at","evidence_json","evidence_hash"),
 "feedback":("id","decision_id","created_at","outcome","note"),
 "rubric_versions":("version","created_at","rubric_json","rubric_hash"),
 "test_runs":("id","started_at","suite_version","passed","failed","report_json"),
 "release_versions":("version","created_at","status","manifest_hash"),
 "reward_events":("id","decision_id","created_at","reward","reward_level","reward_kind","source","verified","note"),
 "lessons_learned":("id","created_at","source","lesson","evidence_json","status")
}
LESSONS=("PROPOSED","REVIEWED","APPROVED","REJECTED")
def require(ok,msg):
 if not ok: raise ValueError(msg)
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def hashobj(v):return hashlib.sha256(canonical(v).encode()).hexdigest()
def filehash(path):
 with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def quiet(path):
 for suffix in ("-wal","-journal","-shm"):
  p=Path(str(path)+suffix);require(not p.exists() or (p.is_file() and p.stat().st_size==0),"database attivo o journal pendente: acquisire una copia coerente")
def summarize(path):
 path=Path(path).absolute();st=path.lstat()
 require(stat.S_ISREG(st.st_mode) and not path.is_symlink() and 0<st.st_size<=256*1024*1024,"sorgente non regolare o troppo grande")
 quiet(path);before=filehash(path)
 with sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True) as db:
  db.execute("PRAGMA query_only=ON");db.execute("PRAGMA trusted_schema=OFF")
  require(db.execute("PRAGMA quick_check").fetchone()==("ok",),"database storico non integro")
  tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
  require(tables==set(TABLES),"schema non riconosciuto: nessun dato letto")
  for name,cols in TABLES.items():
   require(tuple(r[1] for r in db.execute(f'PRAGMA table_info("{name}")'))==cols,"schema non riconosciuto")
  counts={name:db.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0] for name in TABLES}
  require(all(type(x) is int and 0<=x<=2**53-1 for x in counts.values()),"conteggi non validi")
  verified=db.execute("SELECT count(*) FROM reward_events WHERE verified = 1").fetchone()[0]
  lessons={status:db.execute("SELECT count(*) FROM lessons_learned WHERE status = ?",(status,)).fetchone()[0] for status in LESSONS}
  require(sum(lessons.values())==counts["lessons_learned"] and 0<=verified<=counts["reward_events"],"stati storici non riconosciuti")
 quiet(path);after=filehash(path);st2=path.lstat()
 require(before==after and (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)==(st2.st_dev,st2.st_ino,st2.st_size,st2.st_mtime_ns),"sorgente cambiata durante la lettura")
 payload={"format":"PENSAI_HISTORY_0.2","source_sha256":before,"captured_at":dt.datetime.now(dt.timezone.utc).isoformat(),"counts":counts,"lesson_status_counts":lessons,"reward_marked_verified":verified,"trust":"LEGACY_DECLARED_NOT_AUTHENTICATED","execution_authorized":False}
 return {"payload":payload,"sha256":hashobj(payload)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path);p.add_argument("--out",type=Path,required=True)
 a=p.parse_args();os.umask(0o077)
 try:
  result=summarize(a.source)
  dst=a.out.absolute()
  require(dst!=a.source.absolute() and not dst.is_symlink(),"destinazione non valida")
  require(dst.parent.is_dir() and not dst.parent.is_symlink(),"cartella destinazione non valida")
  # Exclusively create a new private file. Never replace a snapshot or database.
  fd=os.open(dst,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
  with os.fdopen(fd,"w",encoding="utf-8") as f:f.write(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
  print(json.dumps({"valid":True,"counts":result["payload"]["counts"],"sha256":result["sha256"]},sort_keys=True));return 0
 except (ValueError,OSError,sqlite3.Error) as e:
  print("RIFIUTATO: "+str(e),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
