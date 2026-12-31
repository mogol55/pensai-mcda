"""Experimental, explicit same-origin HTTP session; no disk persistence or JS bridge."""
import base64,datetime as dt,email.utils,hashlib,json,re,subprocess,sys,time,threading
from dataclasses import dataclass
from http.cookies import SimpleCookie,CookieError
from pathlib import Path
from urllib.parse import urlsplit,urljoin,urlencode
from html.parser import HTMLParser
from engine import address,PinnedHTTPS,resolve,AGENT,NavError,REDIRECTS,clean
from resources import Resource,unpack_gzip
from policy import document_policy

MAX=2*1024*1024
TOKEN=re.compile(r"^[A-Za-z0-9!#$%&'*+.^_`|~-]{1,80}$")
VALUE=re.compile(r"^[\x21\x23-\x2b\x2d-\x3a\x3c-\x5b\x5d-\x7e]{0,1024}$")

def host(url):return urlsplit(address(url)).hostname
def scope(url):return "https://"+host(url)
def basic(user,password):
    if not isinstance(user,str) or not isinstance(password,str) or not user or ":" in user or len(user)>160 or len(password)>512 or any(ord(c)<32 or ord(c)==127 for c in user+password):raise NavError("CREDENZIALI_NON_VALIDE")
    return "Basic "+base64.b64encode((user+":"+password).encode()).decode()

@dataclass
class Cookie:
    name:str
    value:str
    path:str
    until:float

class Jar:
    def __init__(self,origin):self.origin=scope(origin);self.cookies={}
    def receive(self,url,headers,now=None):
        if scope(url)!=self.origin:raise NavError("SESSIONE_ORIGINE_DIVERSA")
        now=time.time() if now is None else now
        for line in headers[:16]:
            if not isinstance(line,str) or len(line)>2048 or any(ord(c)<32 for c in line):continue
            try:
                parsed=SimpleCookie();parsed.load(line)
            except CookieError:continue
            if len(parsed)!=1:continue
            for name,m in parsed.items():
                if not TOKEN.fullmatch(name) or not VALUE.fullmatch(m.value) or m["domain"] or not m["secure"] or not m["httponly"] or m["samesite"].lower() not in ("","lax","strict"):continue
                path=m["path"] or (urlsplit(url).path.rsplit("/",1)[0] or "/")
                if not path.startswith("/") or len(path)>512 or any(ord(c)<32 or ord(c)==127 for c in path):continue
                if name.startswith("__Host-") and m["path"]!="/":continue
                until=now+3600
                try:
                    if m["max-age"]:until=now+min(3600,int(m["max-age"]))
                    elif m["expires"]:until=min(until,email.utils.parsedate_to_datetime(m["expires"]).timestamp())
                except (ValueError,TypeError,OverflowError):continue
                key=(name,path)
                if until<=now:self.cookies.pop(key,None)
                elif len(self.cookies)<32 or key in self.cookies:self.cookies[key]=Cookie(name,m.value,path,until)
    def header(self,url,now=None):
        if scope(url)!=self.origin:raise NavError("SESSIONE_ORIGINE_DIVERSA")
        now=time.time() if now is None else now;path=urlsplit(url).path or "/";out=[]
        for key,c in list(self.cookies.items()):
            if c.until<=now:del self.cookies[key];continue
            if path==c.path or (path.startswith(c.path) and (c.path.endswith("/") or path[len(c.path):].startswith("/"))):
                out.append(c)
        value="; ".join(c.name+"="+c.value for c in sorted(out,key=lambda c:(-len(c.path),c.name)))
        if len(value)>4096:raise NavError("COOKIE_LIMITE")
        return value

def single(url,method,body,authorization,cookie,origin):
    url=address(url)
    if scope(url)!=origin or method not in {"GET","POST"} or len(body)>8192:raise NavError("SESSIONE_RICHIESTA_NON_VALIDA")
    if method=="GET" and body:raise NavError("SESSIONE_RICHIESTA_NON_VALIDA")
    if authorization and (not re.fullmatch(r"Basic [A-Za-z0-9+/=]{1,1024}",authorization)):raise NavError("AUTH_NON_VALIDA")
    if any(ord(c)<32 or ord(c)>126 for c in cookie) or len(cookie)>4096:raise NavError("COOKIE_NON_VALIDO")
    p=urlsplit(url);c=PinnedHTTPS(p.hostname,resolve(p.hostname))
    headers={"User-Agent":AGENT,"Accept":"text/html,text/plain,application/xhtml+xml","Accept-Encoding":"gzip, identity","Connection":"close"}
    if authorization:headers["Authorization"]=authorization
    if cookie:headers["Cookie"]=cookie
    if method=="POST":headers["Content-Type"]="application/x-www-form-urlencoded";headers["Origin"]=origin
    try:
        c.request(method,p.path+("?" + p.query if p.query else ""),body=body if method=="POST" else None,headers=headers)
        r=c.getresponse();h={"cookies":r.headers.get_all("Set-Cookie",[])[:16],"challenge":r.headers.get_all("WWW-Authenticate",[])[:8]}
        if r.status in REDIRECTS:
            loc=r.headers.get_all("Location",[])
            if len(loc)!=1:raise NavError("REDIRECT_NON_VALIDO")
            h["location"]=loc[0];return r.status,h,b""
        if r.status==401:return 401,h,b""
        if r.status!=200:return r.status,h,b""
        for k in ("Content-Type","Content-Length","Content-Encoding","Transfer-Encoding"):
            if len(r.headers.get_all(k,[]))>1:raise NavError("HEADER_AMBIGUO")
        ct=r.getheader("Content-Type","").strip().lower()
        if ct.split(";",1)[0].strip() not in {"text/html","application/xhtml+xml","text/plain"}:raise NavError("SESSIONE_FORMATO_NON_SUPPORTATO")
        enc=r.getheader("Content-Encoding","identity").strip().lower();length=r.getheader("Content-Length");te=r.getheader("Transfer-Encoding")
        if enc not in {"identity","gzip"} or (te and (te.strip().lower()!="chunked" or length is not None)):raise NavError("HEADER_NON_VALIDO")
        if length is not None and (not length.isascii() or not length.isdecimal() or len(length)>10 or int(length)>MAX):raise NavError("SESSIONE_RISORSA_TROPPO_GRANDE")
        raw=r.read(MAX+1)
        if len(raw)>MAX or (length is not None and len(raw)!=int(length)):raise NavError("SESSIONE_RISORSA_INCOMPLETA")
        h["content-type"]=ct;h["csp"]=("; ".join(r.headers.get_all("Content-Security-Policy",[]))[:8192] or "CSP_PRESENTE") if r.headers.get_all("Content-Security-Policy",[]) else ""
        return 200,h,unpack_gzip(raw,MAX) if enc=="gzip" else raw
    finally:c.close()

def bounded(url,method,body,auth,cookie,origin):
    try:
        p=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker"],
          input=json.dumps([url,method,base64.b64encode(body).decode(),auth,cookie,origin]).encode(),capture_output=True,timeout=22,check=False)
        if p.returncode or len(p.stdout)>MAX*2+64000:raise NavError("SESSIONE_WORKER_FALLITO")
        obj=json.loads(p.stdout)
        if "error" in obj:raise NavError(obj["error"])
        return obj["status"],obj["headers"],base64.b64decode(obj["body"],validate=True)
    except subprocess.TimeoutExpired as e:raise NavError("SESSIONE_TEMPO_SCADUTO") from e
    except NavError:raise
    except (OSError,ValueError,KeyError,TypeError) as e:raise NavError("SESSIONE_WORKER_FALLITO") from e

class Session:
    def __init__(self,url,get=bounded):
        self.origin=scope(url);self.jar=Jar(url);self.get=get;self.auth="";self.challenged=False;self.auth_url="";self.challenge_url="";self.closed=False;self.lock=threading.RLock()
    def close(self):
        with self.lock:
            self.closed=True;self.auth="";self.jar.cookies.clear();self.challenged=False;self.auth_url="";self.challenge_url=""
    def request(self,url,method="GET",fields=None):
        if self.closed:raise NavError("SESSIONE_CHIUSA")
        u=address(url)
        if scope(u)!=self.origin:raise NavError("SESSIONE_ORIGINE_DIVERSA")
        if method=="POST":
            if not isinstance(fields,dict) or not 1<=len(fields)<=12 or any(not TOKEN.fullmatch(k) or not isinstance(v,str) or len(v)>1000 or any(ord(c)<32 or ord(c)==127 for c in v) for k,v in fields.items()):raise NavError("SESSIONE_POST_NON_VALIDO")
            data=urlencode(fields).encode()
        elif method=="GET" and fields is None:data=b""
        else:raise NavError("SESSIONE_METODO_NON_VALIDO")
        if len(data)>8192:raise NavError("SESSIONE_POST_TROPPO_GRANDE")
        initial=u;seen=set();chain=[]
        for _ in range(4):
            if u in seen:raise NavError("REDIRECT_CICLICO")
            seen.add(u)
            with self.lock:
                if self.closed:raise NavError("SESSIONE_CHIUSA")
                auth=self.auth if u==self.auth_url and method=="GET" else ""
                cookie=self.jar.header(u)
            status,h,body=self.get(u,method,data,auth,cookie,self.origin)
            with self.lock:
                if self.closed:raise NavError("SESSIONE_CHIUSA")
                self.jar.receive(u,h.get("cookies",[]))
                if status==401:
                    self.challenged=any(re.match(r"^Basic(?:\s|$)",x,re.I) for x in h.get("challenge",[]) if isinstance(x,str))
                    # Never keep a rejected credential.
                    self.auth="";self.auth_url="";self.challenge_url=u if self.challenged else ""
                    raise NavError("SESSIONE_BASIC_RICHIESTA" if self.challenged else "SESSIONE_HTTP_401")
                if status in REDIRECTS:
                    dst=address(urljoin(u,h.get("location","")))
                    if scope(dst)!=self.origin:raise NavError("SESSIONE_REDIRECT_ALTRO_DOMINIO")
                    if method=="POST":
                        if status in (307,308):raise NavError("SESSIONE_POST_REDIRECT_RIFIUTATO")
                        method="GET";data=b""
                    chain.append(u);u=dst;continue
                if status!=200:raise NavError("SESSIONE_HTTP_"+str(status))
                self.challenged=False;self.challenge_url=""
                if h.get("content-type","").split(";",1)[0].strip() not in {"text/html","application/xhtml+xml","text/plain"} or len(body)>MAX:raise NavError("SESSIONE_RISORSA_NON_VALIDA")
                return Resource(u,initial,chain,h["content-type"],body,"",h.get("csp",""))
        raise NavError("TROPPI_REDIRECT")
    def authenticate(self,url,user,password):
        with self.lock:
            if self.closed or not self.challenged or address(url)!=self.challenge_url or scope(url)!=self.origin:raise NavError("SESSIONE_BASIC_NON_RICHIESTA")
            self.auth=basic(user,password);self.auth_url=address(url)
        try:return self.request(url)
        except BaseException:
            with self.lock:self.auth="";self.auth_url=""
            raise

@dataclass
class LoginForm:
    action:str
    fields:list
    valid:bool=True

class FormParser(HTMLParser):
    def __init__(self,url):
        super().__init__(convert_charrefs=True);self.url=url;self.forms=[];self.current=None;self.stack=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        hidden=any(v for _,v in self.stack) or tag in {"template","noscript","iframe","frame","object","embed","svg","math","script","style"} or "hidden" in a or "inert" in a or (a.get("aria-hidden") or "").lower()=="true"
        if tag not in {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr","frame"}:
            if len(self.stack)>=128:raise NavError("LOGIN_HTML_TROPPO_COMPLESSO")
            self.stack.append((tag,hidden))
        if self.current and (hidden or len(a)!=len(attrs)):self.current.valid=False
        if self.current and (any(k in a for k in ("form","formaction","formmethod","formenctype","formtarget")) or tag in ("iframe","template","fieldset") or "hidden" in a or "inert" in a):self.current.valid=False
        if tag=="form":
            if self.current:self.current.valid=False
            try:
                action=address(urljoin(self.url,a.get("action") or self.url))
                valid=not hidden and len(a)==len(attrs) and not any(k in a for k in ("hidden","inert","target")) and scope(action)==scope(self.url) and (a.get("method") or "get").lower()=="post" and (a.get("enctype") or "application/x-www-form-urlencoded").lower()=="application/x-www-form-urlencoded"
            except NavError:action="";valid=False
            self.current=LoginForm(action,[],valid)
            if len(self.forms)<12:self.forms.append(self.current)
        if self.current and tag in {"input","select","textarea"}:
            if "disabled" in a:return
            if tag!="input":self.current.valid=False;return
            typ=(a.get("type") or "text").lower();name=a.get("name") or ""
            if typ in {"submit","button","reset"}:return
            if typ not in {"text","email","password","hidden"} or not TOKEN.fullmatch(name) or len(self.current.fields)>=12 or any(f[0]==name for f in self.current.fields):self.current.valid=False;return
            value=a.get("value") or ""
            if len(value)>1000 or any(ord(c)<32 for c in value):self.current.valid=False;return
            self.current.fields.append((name,typ,value if typ=="hidden" else ""))
    def handle_endtag(self,tag):
        if tag=="form":self.current=None
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                if not any(h and not self.stack[i][1] for _,h in self.stack[i+1:]):del self.stack[i:]
                break

def login_forms(raw,url):
    if document_policy(raw):return []
    p=FormParser(url);p.feed(raw);p.close()
    return [f for f in p.forms if f.valid and any(typ=="password" for _,typ,_ in f.fields)]

if __name__=="__main__":
    try:
        if sys.argv[1:]!=["--worker"]:raise NavError("WORKER_NON_VALIDO")
        u,m,b,a,k,o=json.loads(sys.stdin.buffer.read(50000))
        status,h,body=single(u,m,base64.b64decode(b,validate=True),a,k,o)
        result={"status":status,"headers":h,"body":base64.b64encode(body).decode()}
    except NavError as e:result={"error":e.code}
    except Exception:result={"error":"SESSIONE_RETE_FALLITA"}
    print(json.dumps(result,separators=(",",":")))
