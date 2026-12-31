"""Navigator Daily: user-initiated HTTPS document requests, no browser runtime."""
import datetime as dt
import hashlib
import http.client
from html.parser import HTMLParser
import ipaddress
import json
import re
import socket
import ssl
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, urljoin, quote, unquote, urlencode
from dataclasses import dataclass, asdict

VERSION = "1.1.0"
AGENT = "PENSAI-Navigator/1.1 (+https://github.com/mogol55/pensai-mcda)"
LIMIT = 2 * 1024 * 1024
MAX_LINKS = 300
MAX_TEXT = 300_000
HOST = re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$")
BAD_SUFFIX = (".local", ".localhost", ".internal", ".invalid", ".test", ".onion", ".home", ".arpa")
MEDIA = {"text/html", "application/xhtml+xml", "text/plain", "application/json"}
REDIRECTS = {301, 302, 303, 307, 308}

class NavError(ValueError):
    def __init__(self, code, detail=""):
        self.code, self.detail = code, detail
        super().__init__(code + (": " + detail if detail else ""))

def clean(s, n=300):
    if not isinstance(s, str): return ""
    return " ".join("".join(c if not unicodedata.category(c).startswith("C") else " " for c in s).split())[:n]

def address(raw):
    if not isinstance(raw, str) or not 1 <= len(raw) <= 4096 or any(ord(c)<32 or ord(c)==127 or c=="\\" for c in raw):
        raise NavError("URL_NON_VALIDO")
    raw=raw.strip()
    if "://" not in raw: raw="https://"+raw
    try:
        p=urlsplit(raw)
        if p.scheme.lower()!="https" or p.username is not None or p.password is not None or p.port not in (443,None):
            raise NavError("SOLO_HTTPS_PUBBLICO")
        host=(p.hostname or "").encode("idna").decode("ascii").lower()
        if not HOST.fullmatch(host) or host.endswith(BAD_SUFFIX) or p.netloc.lower().endswith("."):
            raise NavError("HOST_NON_PUBBLICO")
        if any(c.isspace() for c in p.netloc) or "%" in p.netloc:
            raise NavError("HOST_NON_VALIDO")
        for value in (p.path,p.query):
            if re.search(r"%(?![0-9a-fA-F]{2})",value): raise NavError("ENCODING_NON_VALIDO")
            decoded=unquote(value,errors="strict")
            if any(ord(c)<32 or ord(c)==127 or c=="\\" for c in decoded): raise NavError("URL_NON_VALIDO")
        path=p.path or "/"
        if any(x in (".","..") for x in unquote(path).split("/")): raise NavError("PERCORSO_AMBIGUO")
        result=urlunsplit(("https",host,quote(path,safe="/!$&'()*+,-.:;=@_~%"),quote(p.query,safe="!$&'()*+,-./:;=?@_~%"),""))
        if len(result)>4096: raise NavError("URL_TROPPO_LUNGO")
        return result
    except NavError: raise
    except (ValueError,UnicodeError) as e: raise NavError("URL_NON_VALIDO") from e

def public_ip(ip):
    try:
        a=ipaddress.ip_address(ip)
        if a.version==6 and (a not in ipaddress.IPv6Network("2000::/3") or a.sixtofour or a.teredo):return False
        return a.is_global and not (a.is_multicast or a.is_reserved or a.is_loopback or a.is_link_local or a.is_unspecified or getattr(a,"ipv4_mapped",None))
    except ValueError: return False

def resolve(host):
    rows=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM,proto=socket.IPPROTO_TCP)
    if not rows or any(not public_ip(r[4][0]) for r in rows): raise NavError("DNS_NON_PUBBLICO")
    # Prefer IPv4 where available, but allow native public IPv6.
    return sorted(rows,key=lambda a: (a[0]!=socket.AF_INET,a[4][0]))[0]

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,row):
        if not public_ip(row[4][0]): raise NavError("IP_NON_PUBBLICO")
        super().__init__(host,443,timeout=6,context=ssl.create_default_context())
        self.row=row
    def connect(self):
        family,kind,proto,_,endpoint=self.row
        sock=socket.socket(family,kind,proto)
        try:
            sock.settimeout(self.timeout)
            sock.connect(endpoint)
            self.sock=self._context.wrap_socket(sock,server_hostname=self.host)
        except BaseException:
            sock.close()
            raise

def transport(url, accept):
    url=address(url); p=urlsplit(url)
    connection=PinnedHTTPS(p.hostname,resolve(p.hostname))
    try:
        target=p.path+("?" + p.query if p.query else "")
        connection.request("GET",target,headers={"User-Agent":AGENT,"Accept":accept,"Accept-Encoding":"identity","Connection":"close"})
        r=connection.getresponse()
        if r.status in REDIRECTS:
            loc=r.headers.get_all("Location",[])
            if len(loc)!=1: raise NavError("REDIRECT_NON_VALIDO")
            return r.status,{"location":loc[0]},b""
        if r.status!=200: return r.status,{},b""
        for name in ("Content-Type","Content-Length","Content-Encoding","Transfer-Encoding"):
            if len(r.headers.get_all(name,[]))>1: raise NavError("HEADER_AMBIGUO")
        if r.getheader("Content-Encoding","identity").strip().lower()!="identity": raise NavError("COMPRESSIONE_NON_SUPPORTATA")
        length=r.getheader("Content-Length")
        te=r.getheader("Transfer-Encoding")
        if te and (te.strip().lower()!="chunked" or length is not None): raise NavError("LUNGHEZZA_AMBIGUA")
        if length is not None and (not length.isascii() or not length.isdecimal() or len(length)>10 or int(length)>LIMIT): raise NavError("DOCUMENTO_TROPPO_GRANDE")
        ct=r.getheader("Content-Type","").strip().lower()
        if ct.split(";",1)[0].strip() not in MEDIA: raise NavError("FORMATO_NON_SUPPORTATO")
        body=r.read(LIMIT+1)
        if len(body)>LIMIT or (length is not None and len(body)!=int(length)): raise NavError("DOCUMENTO_TROPPO_GRANDE_O_INCOMPLETO")
        return r.status,{"content-type":ct,"x-robots-tag":",".join(r.headers.get_all("X-Robots-Tag",[]))},body
    finally:
        connection.close()

def bounded(url,accept):
    try:
        job=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker"],
            input=json.dumps([url,accept]).encode(),capture_output=True,timeout=18,check=False)
        if job.returncode or len(job.stdout)>LIMIT*3: raise NavError("TRASPORTO_FALLITO")
        obj=json.loads(job.stdout)
        if "error" in obj: raise NavError(obj["error"])
        return obj["status"],obj["headers"],bytes.fromhex(obj["body"])
    except subprocess.TimeoutExpired as e: raise NavError("TEMPO_SCADUTO") from e
    except NavError: raise
    except (OSError,ValueError,KeyError,TypeError) as e: raise NavError("TRASPORTO_FALLITO") from e

def request(url, accept="text/html,application/xhtml+xml,text/plain;q=0.9", get=bounded):
    initial=address(url); current=initial; seen=set(); chain=[]
    for _ in range(4):
        if current in seen: raise NavError("REDIRECT_CICLICO")
        seen.add(current)
        status,headers,body=get(current,accept)
        if status in REDIRECTS:
            raw=headers.get("location","")
            if not raw or any(ord(c)<32 or ord(c)==127 or c=="\\" for c in raw): raise NavError("REDIRECT_NON_VALIDO")
            target=address(urljoin(current,raw))
            if urlsplit(target).hostname!=urlsplit(initial).hostname:
                # The UI asks for explicit approval before opening another host.
                raise NavError("REDIRECT_ALTRO_DOMINIO",target)
            chain.append(current); current=target; continue
        if status!=200: raise NavError("HTTP_"+str(status))
        if len(body)>LIMIT: raise NavError("DOCUMENTO_TROPPO_GRANDE")
        return initial,current,chain,headers,body
    raise NavError("TROPPI_REDIRECT")

def decode(body,ct):
    found=re.search(r"charset\s*=\s*[\"']?([a-z0-9_-]+)",ct,re.I)
    encoding=found.group(1).lower() if found else "utf-8"
    if encoding not in {"utf-8","utf8","us-ascii","ascii","iso-8859-1","windows-1252"}: raise NavError("CHARSET_NON_SUPPORTATO")
    try: return body.decode(encoding,errors="strict")
    except UnicodeError as e: raise NavError("DECODIFICA_FALLITA") from e

class Reader(HTMLParser):
    SKIP={"script","style","iframe","frame","object","embed","svg","math","template","noscript","form","textarea","button","select"}
    VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr","frame"}
    BLOCK={"p","div","section","article","main","h1","h2","h3","h4","h5","h6","li","ul","ol","table","tr","blockquote","pre","header","footer","br","hr"}
    def __init__(self,base):
        super().__init__(convert_charrefs=True)
        self.base=base; self.stack=[]; self.parts=[]; self.title=[]; self.links=[]; self.anchor=None; self.restrictions=[]; self.length=0
    def hidden(self): return any(x[1] for x in self.stack)
    def add(self,text):
        if self.length<MAX_TEXT:
            s=text[:MAX_TEXT-self.length]; self.parts.append(s);self.length+=len(s)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and (a.get("name") or "").lower() in {"robots","pensai-navigator"}:
            self.restrictions.append(a.get("content") or "")
        skip=tag in self.SKIP or "hidden" in a or (a.get("aria-hidden") or "").lower()=="true"
        if tag in self.BLOCK and not self.hidden(): self.add("\n")
        if tag=="a" and not skip and not self.hidden() and len(self.links)<MAX_LINKS:
            self.anchor=(a.get("href") or "",[])
        if tag not in self.VOID:
            if len(self.stack)>=128: raise NavError("HTML_TROPPO_COMPLESSO")
            self.stack.append((tag,skip))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in self.VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        if tag=="a" and self.anchor:
            href,parts=self.anchor;self.anchor=None
            try:
                if not href or href.startswith("#"): raise NavError("LINK_NON_NAVIGABILE")
                url=address(urljoin(self.base,href))
                label=clean(" ".join(parts)) or url
                if len(self.links)<MAX_LINKS and not any(l["url"]==url for l in self.links):
                    self.links.append({"title":label,"url":url})
            except (ValueError,UnicodeError):pass
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                if not any(s for _,s in self.stack[i+1:]):del self.stack[i:]
                break
        if tag in self.BLOCK and not self.hidden():self.add("\n")
    def handle_data(self,data):
        if self.hidden():return
        if any(t=="title" for t,_ in self.stack):self.title.append(data)
        elif not any(t=="head" for t,_ in self.stack):
            self.add(data)
            if self.anchor:self.anchor[1].append(data)

@dataclass
class Document:
    url: str
    requested_url: str
    title: str
    text: str
    links: list
    sha256: str
    size: int
    fetched_at: str
    media_type: str
    redirects: list
    restrictions: list

    def evidence(self):
        # No document body, no assertion of truth or authorship.
        return {k:v for k,v in asdict(self).items() if k not in ("text","links")}

def read_document(url,get=bounded):
    initial,final,chain,headers,body=request(url,get=get)
    ct=headers.get("content-type","");media=ct.split(";",1)[0].strip()
    raw=decode(body,ct); links=[];title=urlsplit(final).hostname
    restrictions=[headers["x-robots-tag"]] if headers.get("x-robots-tag") else []
    if media in {"text/html","application/xhtml+xml"}:
        parser=Reader(final);parser.feed(raw);parser.close()
        title=clean(" ".join(parser.title)) or title
        lines=[" ".join(x.split()) for x in "".join(parser.parts).splitlines()]
        raw="\n\n".join(x for x in lines if x);links=parser.links;restrictions+=parser.restrictions
    elif media!="text/plain":raise NavError("FORMATO_NON_LEGGIBILE")
    # Remove control/format characters; never interpret page content as UI commands.
    raw="".join(c if c in "\n\t" or not unicodedata.category(c).startswith("C") else " " for c in raw)
    return Document(final,initial,title,raw[:MAX_TEXT],links,hashlib.sha256(body).hexdigest(),len(body),dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),media,chain,[clean(x) for x in restrictions if x])

def query_text(q):
    if not isinstance(q,str) or not 1<=len(q.strip())<=200 or any(unicodedata.category(c).startswith("C") for c in q):raise NavError("RICERCA_NON_VALIDA")
    return q.strip()

def search_web(query,provider="Wikipedia IT",searx="",get=bounded):
    query=query_text(query)
    if provider in ("Wikipedia IT","Wikipedia EN"):
        lang="it" if provider.endswith("IT") else "en"
        url=f"https://{lang}.wikipedia.org/w/api.php?"+urlencode({"action":"query","list":"search","srsearch":query,"srlimit":12,"format":"json","formatversion":2})
    elif provider=="Crossref":
        url="https://api.crossref.org/works?"+urlencode({"query":query,"rows":12,"select":"title,DOI,publisher,published,URL"})
    elif provider=="SearXNG":
        base=address(searx)
        p=urlsplit(base)
        if p.path!="/" or p.query:raise NavError("SEARXNG_SOLO_INDIRIZZO_BASE")
        url=base+"search?"+urlencode({"q":query,"format":"json","language":"it"})
    else:raise NavError("PROVIDER_NON_VALIDO")
    _,final,_,headers,body=request(url,"application/json",get)
    if headers.get("content-type","").split(";",1)[0].strip()!="application/json":raise NavError("RISPOSTA_NON_JSON")
    try:
        data=json.loads(decode(body,headers["content-type"]));results=[]
        if provider.startswith("Wikipedia"):
            for row in data["query"]["search"][:12]:
                pageid=row["pageid"]
                if type(pageid) is not int or pageid<1:continue
                results.append((row.get("title"),f"https://{lang}.wikipedia.org/?curid={pageid}","Wikipedia"))
        elif provider=="Crossref":
            for row in data["message"]["items"][:12]:
                titles=row.get("title") or []
                doi=row.get("DOI")
                if not isinstance(doi,str) or not doi.startswith("10.") or "/" not in doi:continue
                results.append((titles[0] if titles else doi,"https://doi.org/"+quote(doi,safe="/"),row.get("publisher","Crossref")))
        else:
            for row in data["results"][:20]:
                results.append((row.get("title"),row.get("url"),row.get("engine","SearXNG")))
        out=[]
        for title,link,source in results:
            if not isinstance(link,str) or not link.startswith("https://"):continue
            try:link=address(link)
            except NavError:continue
            if not any(x["url"]==link for x in out):out.append({"title":clean(title) or link,"url":link,"source":clean(source)})
        return out
    except (TypeError,KeyError,ValueError,AttributeError,RecursionError) as e:raise NavError("RISPOSTA_RICERCA_NON_VALIDA") from e

def local_search(query,docs):
    terms=query_text(query).casefold().split();results=[]
    for d in docs:
        text=(d.title+" "+d.text).casefold()
        if all(t in text for t in terms):results.append({"title":d.title,"url":d.url,"source":"Pagina visitata"})
    return results

if __name__=="__main__":
    try:
        if sys.argv[1:]!=["--worker"]:raise NavError("WORKER_NON_VALIDO")
        url,accept=json.loads(sys.stdin.buffer.read(20000))
        if accept not in ("text/html,application/xhtml+xml,text/plain;q=0.9","application/json"):raise NavError("ACCEPT_NON_VALIDO")
        status,headers,body=transport(url,accept)
        obj={"status":status,"headers":headers,"body":body.hex()}
    except NavError as e:obj={"error":e.code}
    except ssl.SSLError:obj={"error":"TLS_NON_VERIFICATO"}
    except (OSError,http.client.HTTPException,ValueError,TypeError):obj={"error":"RETE_NON_DISPONIBILE"}
    print(json.dumps(obj,separators=(",",":")))
