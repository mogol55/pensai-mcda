"""PENSAI NAVIGATOR: bounded search and source dossier, no code execution or RC4 authority."""
import argparse, datetime as dt, hashlib, json, os, re, sqlite3, sys, unicodedata
from collections import Counter,deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin,urlsplit
from network import Navigator, Rejected, canonical, allowlist, MAX_BODY
FORMAT="PENSAI_NAVIGATOR_SOURCES_1.0"
MAX_PAGES=12
MAX_TERMS=4000
MAX_RESULTS=8
MAX_LINKS=40
MAX_INDEX=25*1024*1024
HEX64=re.compile(r"[a-f0-9]{64}\Z")
TOKEN=re.compile(r"[^\W_]+",re.UNICODE)
def sha(b):return hashlib.sha256(b).hexdigest()
def stable(o):return json.dumps(o,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def now():return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
def safe_title(s):
    s=" ".join(s.split())
    return " ".join("".join(c for c in s if not unicodedata.category(c).startswith("C") and c not in "<>").split())[:160].rstrip()
def tokens(text):
    text=unicodedata.normalize("NFC",text.casefold())
    return [t for t in TOKEN.findall(text) if 2<=len(t)<=32 and any(c.isalpha() for c in t)]
def restrict_robots(raw):
    # Unknown directives are not converted to rights. Any explicit restriction
    # is treated as a reason not to index or follow, conservatively.
    if raw.strip() and any(t not in {"all","index","follow"} for t in re.split(r"[,\s]+",raw.strip().lower()) if t):
        raise Rejected("INDEXING_RESTRICTED")
class StaticText(HTMLParser):
    SKIP={"script","style","iframe","frame","object","embed","svg","math","template","noscript","form","textarea","button","select"}
    VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr","frame"}
    def __init__(self):
        super().__init__(convert_charrefs=True);self.stack=[];self.text=[];self.title=[];self.links=[];self.blocked=False
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and (a.get("name") or "").lower() in {"robots","pensai-navigator","googlebot","bingbot"}:
            try:restrict_robots(a.get("content") or "")
            except Rejected:self.blocked=True
        skip=tag in self.SKIP or "hidden" in a or (a.get("aria-hidden") or "").lower()=="true"
        if tag=="a" and not skip and not any(x[1] for x in self.stack) and len(self.links)<MAX_LINKS and not set((a.get("rel") or "").lower().split())&{"nofollow","sponsored","ugc"}:
            h=a.get("href")
            if isinstance(h,str) and 0<len(h)<=1024:self.links.append(h)
        if tag not in self.VOID:
            if len(self.stack)>=128:raise Rejected("HTML_NESTING_LIMIT")
            self.stack.append((tag,skip))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs);self.handle_endtag(tag)
    def handle_endtag(self,tag):
        # Malformed markup cannot implicitly close a skipped ancestor.
        if self.stack and self.stack[-1][0]==tag:self.stack.pop()
        elif any(t==tag for t,s in self.stack):
            for i in range(len(self.stack)-1,-1,-1):
                if self.stack[i][0]==tag:
                    if not any(s for t,s in self.stack[i+1:]):del self.stack[i:]
                    break
    def handle_data(self,data):
        if any(s for t,s in self.stack):return
        if any(t=="title" for t,s in self.stack):
            self.title.append(data)
        elif not any(t=="head" for t,s in self.stack):self.text.append(data)
def extract(page):
    restrict_robots(page.get("robots_tag",""))
    body=page["body"]
    if len(body)>MAX_BODY:raise Rejected("BODY_LIMIT")
    ct=page["content_type"]
    charset=re.search(r"charset\s*=\s*[\"']?([a-z0-9_-]+)",ct,re.I)
    encoding=charset.group(1).lower() if charset else "utf-8"
    if encoding not in {"utf-8","utf8","us-ascii","ascii","iso-8859-1","windows-1252"}:raise Rejected("CHARSET_UNSUPPORTED")
    try:text=body.decode(encoding,errors="strict")
    except UnicodeError:raise Rejected("DECODE_FAILED")
    if ct.split(";",1)[0].strip()=="text/html":
        parser=StaticText();parser.feed(text);parser.close()
        if parser.blocked:raise Rejected("INDEXING_RESTRICTED")
        title=safe_title(" ".join(parser.title));content=" ".join(parser.text);links=parser.links
    elif ct.split(";",1)[0].strip()=="text/plain":
        title="";content=text;links=[]
    else:raise Rejected("MEDIA_UNSUPPORTED")
    freq=Counter(tokens(content))
    terms=dict(sorted(sorted(freq.items(),key=lambda x:(-x[1],x[0]))[:MAX_TERMS]))
    return title,terms,links
def crawl(nav,seeds,depth=0,limit=MAX_PAGES):
    if type(depth) is not int or not 0<=depth<=2 or type(limit) is not int or not 1<=limit<=MAX_PAGES or not 1<=len(seeds)<=8:raise Rejected("CRAWL_LIMIT")
    queue=deque((canonical(s,nav.allowed),0) for s in seeds);queued={u for u,d in queue};seen=set();docs=[];errors=Counter();attempts=0
    while queue and attempts<limit:
        url,d=queue.popleft()
        if url in seen:continue
        seen.add(url);attempts+=1
        try:
            page=nav.fetch(url);title,terms,links=extract(page)
            if any(x[0]["url"]==page["url"] for x in docs):continue
            meta={"url":page["url"],"requested_url":page["requested_url"],"redirects":page["redirects"],"host":urlsplit(page["url"]).hostname,"title":title,"retrieved_at":now(),"content_type":page["content_type"].split(";",1)[0].strip(),"body_sha256":sha(page["body"]),"body_bytes":len(page["body"])}
            docs.append((meta,terms))
            if d<depth:
                for h in links:
                    try:
                        nxt=canonical(urljoin(page["url"],h),nav.allowed)
                        if nxt not in queued and len(queued)<MAX_PAGES*4:queue.append((nxt,d+1));queued.add(nxt)
                    except (Rejected,ValueError):pass
        except (Rejected,UnicodeError,OSError) as exc:
            code=str(exc)
            errors[code if re.fullmatch(r"[A-Z][A-Z0-9_]{2,60}",code) else "SOURCE_REJECTED"]+=1
    return docs,dict(errors)
SCHEMA="CREATE TABLE documents(id INTEGER PRIMARY KEY, metadata TEXT NOT NULL, digest TEXT NOT NULL); CREATE TABLE terms(doc_id INTEGER NOT NULL, token TEXT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(doc_id,token)) WITHOUT ROWID;"
def build_index(path,docs):
    if len(docs)>MAX_PAGES or not docs:raise Rejected("NO_INDEXABLE_SOURCES")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd);con=None
    try:
        con=sqlite3.connect(path)
        con.executescript(SCHEMA)
        for i,(meta,terms) in enumerate(docs,1):
            con.execute("INSERT INTO documents VALUES (?,?,?)",(i,stable(meta).decode(),sha(stable([meta,terms]))))
            con.executemany("INSERT INTO terms VALUES (?,?,?)",[(i,t,n) for t,n in terms.items()])
        con.commit();con.close();con=None
        verify_index(path)
    except BaseException:
        if con is not None:con.close()
        for p in (path,Path(str(path)+"-journal")):
            if p.exists():p.unlink()
        raise
def file_digest(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_INDEX:raise Rejected("INDEX_INVALID")
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(65536),b""):h.update(chunk)
    return h.hexdigest()
def validate_meta(m):
    if type(m) is not dict or set(m)!={"url","requested_url","redirects","host","title","retrieved_at","content_type","body_sha256","body_bytes"}:raise Rejected("INDEX_METADATA_INVALID")
    if type(m["redirects"]) is not list or any(not isinstance(m[k],str) for k in ("url","requested_url","host","title","retrieved_at","content_type","body_sha256")) or any(not isinstance(u,str) for u in m["redirects"]):raise Rejected("INDEX_METADATA_INVALID")
    hosts=[urlsplit(u).hostname for u in [m["url"],m["requested_url"],*m["redirects"]]]
    allowed=allowlist(set(hosts))
    if len(m["redirects"])>3 or any(canonical(u,allowed)!=u for u in [m["url"],m["requested_url"],*m["redirects"]]) or hosts[0]!=m["host"] or m["title"]!=safe_title(m["title"]) or len(m["title"])>160 or not HEX64.fullmatch(m["body_sha256"]) or type(m["body_bytes"]) is not int or not 0<=m["body_bytes"]<=MAX_BODY or m["content_type"] not in {"text/html","text/plain"}:raise Rejected("INDEX_METADATA_INVALID")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00",m["retrieved_at"]):raise Rejected("INDEX_DATE_INVALID")
    dt.datetime.fromisoformat(m["retrieved_at"])
    if (m["redirects"] and m["redirects"][0]!=m["requested_url"]) or (not m["redirects"] and m["requested_url"]!=m["url"]) or len(set([*m["redirects"],m["url"]]))!=len(m["redirects"])+1:raise Rejected("INDEX_REDIRECT_INVALID")
def verify_index(path,expected=None):
    identity=file_digest(path)
    if expected is not None and (not HEX64.fullmatch(expected) or expected!=identity):raise Rejected("INDEX_HASH_MISMATCH")
    con=sqlite3.connect(path.resolve().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        con.execute("PRAGMA query_only=ON");con.execute("PRAGMA trusted_schema=OFF")
        schema=con.execute("SELECT type,name FROM sqlite_master ORDER BY name").fetchall()
        if schema!=[("table","documents"),("table","terms")] or con.execute("PRAGMA quick_check").fetchone()!=("ok",):raise Rejected("INDEX_SCHEMA_INVALID")
        docs=con.execute("SELECT id,metadata,digest FROM documents ORDER BY id LIMIT 13").fetchall()
        if not 1<=len(docs)<=MAX_PAGES or con.execute("SELECT COUNT(*) FROM terms").fetchone()[0]>MAX_PAGES*MAX_TERMS:raise Rejected("INDEX_SIZE_INVALID")
        out=[];urls=set();n=0
        for expected_id,(i,raw,digest) in enumerate(docs,1):
            if i!=expected_id or not isinstance(raw,str) or len(raw)>10000:raise Rejected("INDEX_METADATA_INVALID")
            m=json.loads(raw);validate_meta(m)
            rows=con.execute("SELECT token,count FROM terms WHERE doc_id=? ORDER BY token LIMIT ?",(i,MAX_TERMS+1)).fetchall()
            terms=dict(rows)
            if len(rows)>MAX_TERMS or any(tokens(t)!=[t] or type(c) is not int or not 1<=c<=MAX_BODY for t,c in rows) or sha(stable([m,terms]))!=digest or m["url"] in urls:raise Rejected("INDEX_DIGEST_INVALID")
            n+=len(rows);urls.add(m["url"]);out.append((m,terms))
        if n!=con.execute("SELECT COUNT(*) FROM terms").fetchone()[0] or file_digest(path)!=identity:raise Rejected("INDEX_DIGEST_INVALID")
        return identity,out
    finally:con.close()
def search(path,query,expected=None):
    if not isinstance(query,str) or not 1<=len(query)<=160 or any(unicodedata.category(c).startswith("C") for c in query):raise Rejected("QUERY_INVALID")
    q=sorted(set(tokens(query)))
    if not 1<=len(q)<=12:raise Rejected("QUERY_INVALID")
    identity,docs=verify_index(path,expected)
    results=[(sum(t[z] for z in q),m) for m,t in docs if all(z in t for z in q)]
    results.sort(key=lambda x:(-x[0],x[1]["url"]))
    shown=[m for _,m in results[:MAX_RESULTS]]
    return {"format":FORMAT,"status":"UNVERIFIED_CONTENT","index_sha256":identity,"query_term_count":len(q),"matched_count":len(results),"sources":shown,"distinct_hosts":len({m["host"] for m in shown}),"distinct_content_hashes":len({m["body_sha256"] for m in shown}),"independence":"NOT_ESTABLISHED","verification":"DECLARED_HTTPS_AND_FINGERPRINT_ONLY","decision_authorized":False}
def recheck(nav,path,url,expected=None):
    _,docs=verify_index(path,expected);url=canonical(url,nav.allowed);m=next((m for m,t in docs if m["url"]==url),None)
    if m is None:raise Rejected("SOURCE_NOT_INDEXED")
    page=nav.fetch(url);extract(page)
    return {"status":"UNCHANGED_BYTES" if page["url"]==url and sha(page["body"])==m["body_sha256"] else "CHANGED_OR_REDIRECTED","content_truth":"NOT_VERIFIED","checked_at":now(),"decision_authorized":False}
def new_json(path,x):
    raw=stable(x)+b"\n";fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw)
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    c=sub.add_parser("crawl");c.add_argument("--allow-host",action="append",required=True);c.add_argument("--seed",action="append",required=True);c.add_argument("--depth",type=int,default=0);c.add_argument("--limit",type=int,default=4);c.add_argument("--out",type=Path,required=True)
    q=sub.add_parser("search");q.add_argument("--index",type=Path,required=True);q.add_argument("--query",required=True);q.add_argument("--out",type=Path,required=True);q.add_argument("--expected-sha256")
    v=sub.add_parser("verify");v.add_argument("--index",type=Path,required=True);v.add_argument("--expected-sha256")
    r=sub.add_parser("recheck");r.add_argument("--index",type=Path,required=True);r.add_argument("--allow-host",action="append",required=True);r.add_argument("--url",required=True);r.add_argument("--expected-sha256")
    a=p.parse_args()
    try:
        if a.action=="crawl":
            if a.out.exists() or a.out.is_symlink():raise Rejected("OUTPUT_EXISTS")
            docs,errors=crawl(Navigator(a.allow_host),a.seed,a.depth,a.limit)
            if not docs:print(json.dumps({"indexed":0,"rejections":errors}));return 2
            build_index(a.out,docs);print(json.dumps({"indexed":len(docs),"index_sha256":file_digest(a.out),"rejections":errors}))
        elif a.action=="search":
            x=search(a.index,a.query,a.expected_sha256);new_json(a.out,x);print(json.dumps({"matched":x["matched_count"],"independence":x["independence"]}))
        elif a.action=="verify":
            h,docs=verify_index(a.index,a.expected_sha256);print(json.dumps({"index_sha256":h,"documents":len(docs),"source_truth":"NOT_VERIFIED","external_anchor":a.expected_sha256 is not None}))
        else:print(json.dumps(recheck(Navigator(a.allow_host),a.index,a.url,a.expected_sha256)))
    except (ValueError,OSError,sqlite3.Error,TypeError,KeyError,AttributeError,RecursionError) as e:
        print("NAVIGATOR: operazione rifiutata.",file=sys.stderr);return 2
    return 0
if __name__=="__main__":raise SystemExit(main())
