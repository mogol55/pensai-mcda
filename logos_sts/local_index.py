"""Private, offline indexed consultation of pinned LOGOS and STS sources."""
import argparse, hashlib, json, os, re, sqlite3, stat, unicodedata, zipfile
from pathlib import Path
HERE = Path(__file__).parent
FORMAT = "PENSAI_LOGOS_STS_QUERY_1.1"
STATUS = "LOCAL_UNREVIEWED"
MAX_LINE = 1024 * 1024
MEMBER = "pensai-lessico/assets/entries.jsonl"
MAX_ZIP = 10_000_000
MAX_MEMBER = 40_000_000
LIMIT = 20
RELATED_LIMIT = 60
LANG = ("ar","de","en","es","fr","id","it","ja","pt","zh")
def norm(s): return unicodedata.normalize("NFC",s.strip().casefold())
def form_norm(s): return unicodedata.normalize("NFC",s.strip().lower())
def safe_form(s):
    return 0<len(s)<=128 and all(c.isalpha() or c in "-'’ " for c in s) and re.fullmatch(r"[^\W\d_]+(?:[-'’ ][^\W\d_]+)*",s) is not None
def safe_text(s,n=200):
    return isinstance(s,str) and 0<len(s)<=n and not any(unicodedata.category(c).startswith("C") or c in "<>" for c in s)
def digest(path):
    if path.is_symlink() or not path.is_file(): raise ValueError("Non è un file regolare")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""):h.update(b)
    return h.hexdigest()
def pinned(path,sha,size=None):
    if size is not None and path.stat().st_size!=size:raise ValueError("Dimensione diversa dal manifesto")
    if digest(path)!=sha:raise ValueError("SHA-256 diverso dal manifesto: "+path.name)
def read_json(line):
    if len(line)>MAX_LINE:raise ValueError("Record troppo lungo")
    def pairs(xs):
        d={}
        for k,v in xs:
            if k in d:raise ValueError("Chiave duplicata")
            d[k]=v
        return d
    x=json.loads(line,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("Costante JSON non valida")))
    if not isinstance(x,dict):raise ValueError("Record non oggetto")
    return x
def lexical_rows(path,meta):
    if path.stat().st_size>MAX_ZIP:raise ValueError("Archivio troppo grande")
    pinned(path,meta["sha256"],meta["bytes"])
    with zipfile.ZipFile(path) as z:
        members=[i for i in z.infolist() if i.filename==MEMBER]
        if len(members)!=1 or members[0].file_size>MAX_MEMBER or members[0].flag_bits&1:raise ValueError("Membro lessicale inatteso")
        count=filtered=0
        with z.open(members[0]) as f:
            while (line:=f.readline(MAX_LINE+1)):
                x=read_json(line);count+=1
                if not set(x).issubset({"f","k","l","c"}) or not isinstance(x.get("f"),str) or not isinstance(x.get("k"),str) or ("l" in x and not isinstance(x["l"],str)):raise ValueError("Record lessicale non valido")
                s=form_norm(x["f"])
                if safe_form(s):yield (s,)
                else:filtered+=1
        if count!=meta["records"] or filtered!=meta["filtered"]:raise ValueError("Conteggio lessicale diverso")
    # Detect mutation between initial checksum and actual extraction.
    pinned(path,meta["sha256"],meta["bytes"])
def semantic_rows(path,meta):
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=meta["bytes"]:raise ValueError("Sorgente semantica non valida")
    n=filtered=0;h=hashlib.sha256();quarantine={q["line"]:q["sha256"] for q in meta.get("quarantine",[])};seen=set()
    with path.open("rb") as f:
        while (line:=f.readline(MAX_LINE+1)):
            h.update(line);n+=1
            if n in quarantine:
                if hashlib.sha256(line).hexdigest()!=quarantine[n]:raise ValueError("Quarantena diversa")
                seen.add(n);continue
            x=read_json(line)
            if not all(isinstance(x.get(k),str) and x[k] for k in ("sense_id","lemma","synset_id","source_id","language")) or x["language"]!=meta["language"] or x["source_id"]!=meta["source_id"] or not isinstance(x.get("relations"),list) or not (x.get("definition") is None or isinstance(x["definition"],str)):raise ValueError("Record semantico non valido")
            if not safe_text(x["sense_id"],240) or not safe_text(x["lemma"],200) or not safe_text(x["source_id"],80):
                filtered+=1;continue
            a=x.get("concept_anchor")
            # No conversion of synset offsets to ILI; no inferred crosswalk.
            a=a if isinstance(a,str) and re.fullmatch(r"i[0-9]{1,12}",a) else None
            yield (x["sense_id"],x["language"],x["lemma"],norm(x["lemma"]),a,x["source_id"])
    if seen!=set(quarantine) or n!=meta["records"] or h.hexdigest()!=meta["sha256"]:raise ValueError("Conteggio o SHA-256 semantico diverso")
    # Exposed separately; skipped forms are not asserted false.
    if "index_filtered" in meta and filtered!=meta["index_filtered"]:raise ValueError("Filtro semantico non riproducibile")
def manifest(path=HERE/"manifest.json"):
    b=path.read_bytes();return json.loads(b),hashlib.sha256(b).hexdigest()
def checked_baselines(root,m):
    for entry in m["baselines"]:
        pinned(root/"03_FONTI_LESSICALI"/entry["file"],entry["sha256"])
def create_index(lex,root,out,m,identity):
    # Validate canonical sources before using derivative data.
    checked_baselines(root,m)
    fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
    con=None
    try:
        con=sqlite3.connect(out)
        con.execute("PRAGMA journal_mode=DELETE")
        con.executescript("CREATE TABLE meta(k TEXT PRIMARY KEY,v TEXT NOT NULL); CREATE TABLE forms(form TEXT PRIMARY KEY) WITHOUT ROWID; CREATE TABLE senses(id TEXT PRIMARY KEY,lang TEXT NOT NULL,lemma TEXT NOT NULL,key TEXT NOT NULL,anchor TEXT,source TEXT NOT NULL);")
        con.executemany("INSERT INTO forms VALUES (?)",lexical_rows(lex,m["lexicon"]))
        for src in m["semantic"]:
            con.executemany("INSERT INTO senses VALUES (?,?,?,?,?,?)",semantic_rows(root/"04_ARCHIVIO_SEMANTICO"/"normalizzato"/src["file"],src))
        con.executescript("CREATE INDEX lookup_lemma ON senses(lang,key,id); CREATE INDEX shared_anchor ON senses(anchor,lang,id);")
        con.execute("INSERT INTO meta VALUES (?,?)",("manifest_sha256",identity))
        con.execute("INSERT INTO meta VALUES (?,?)",("status",STATUS))
        result={"forms":con.execute("SELECT COUNT(*) FROM forms").fetchone()[0],"senses":con.execute("SELECT COUNT(*) FROM senses").fetchone()[0]}
        con.commit();con.close();con=None
        return result
    except BaseException:
        if con is not None:con.close()
        for p in (out,Path(str(out)+"-journal")):
            if p.exists():p.unlink()
        raise
def consult(path,language,term,identity):
    if language not in LANG or not safe_text(term,160) or not norm(term):raise ValueError("Termine o lingua non valido")
    if not path.is_file() or path.is_symlink():raise ValueError("Indice non valido")
    con=sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        con.execute("PRAGMA query_only=ON")
        con.execute("PRAGMA trusted_schema=OFF")
        meta=dict(con.execute("SELECT k,v FROM meta"))
        if meta!={"manifest_sha256":identity,"status":STATUS}:raise ValueError("Indice non allineato al manifesto")
        q=norm(term);args=(language,q)
        n=con.execute("SELECT COUNT(*) FROM senses WHERE lang=? AND key=?",args).fetchone()[0]
        def records(rows):return [dict(zip(("id","language","lemma","anchor","source"),r)) for r in rows]
        matches=records(con.execute("SELECT id,lang,lemma,anchor,source FROM senses WHERE lang=? AND key=? ORDER BY id LIMIT ?",(*args,LIMIT)))
        anchors=sorted({m["anchor"] for m in matches if m["anchor"]})
        related=[]; related_count=0
        if anchors:
            marks=",".join("?" for _ in anchors)
            param=(*anchors,language)
            related_count=con.execute("SELECT COUNT(*) FROM senses WHERE anchor IN ("+marks+") AND lang<>?",param).fetchone()[0]
            related=records(con.execute("SELECT id,lang,lemma,anchor,source FROM senses WHERE anchor IN ("+marks+") AND lang<>? ORDER BY anchor,lang,id LIMIT ?",(*param,RELATED_LIMIT)))
        present=None if language!="it" else bool(con.execute("SELECT 1 FROM forms WHERE form=?",(form_norm(term),)).fetchone())
        return {"format":FORMAT,"status":STATUS,"manifest_sha256":identity,"query":term,"language":language,"lexical_present":present,"match_count":n,"matches":matches,"related_count":related_count,"related":related}
    finally:con.close()
def write_new(path,x):
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w",encoding="utf-8") as f:json.dump(x,f,ensure_ascii=False,separators=(",",":"))
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    b=sub.add_parser("build");b.add_argument("--lexicon",required=True,type=Path);b.add_argument("--sts-root",required=True,type=Path);b.add_argument("--output",required=True,type=Path)
    q=sub.add_parser("lookup");q.add_argument("--index",required=True,type=Path);q.add_argument("--language",required=True,choices=LANG);q.add_argument("--term",required=True);q.add_argument("--output",required=True,type=Path)
    a=p.parse_args();m,identity=manifest()
    if a.action=="build":print(json.dumps(create_index(a.lexicon,a.sts_root,a.output,m,identity)))
    else:
        x=consult(a.index,a.language,a.term,identity);write_new(a.output,x)
        print(json.dumps({"matches":x["match_count"],"related":x["related_count"],"lexical_present":x["lexical_present"]}))
if __name__=="__main__":main()
