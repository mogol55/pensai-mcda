"""Browser-independent, deny-by-default HTTPS transport for an operator allowlist."""
import http.client, ipaddress, json, re, socket, ssl, subprocess, sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, urljoin, unquote
import time, math
AGENT="PENSAI-Navigator/1.0"
MAX_BODY=512*1024
MAX_ROBOTS=128*1024
MAX_URL=1024
MAX_REDIRECTS=3
HOST_RE=re.compile(r"(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?\Z")
class Rejected(ValueError):pass
def host_name(s):
    if not isinstance(s,str) or not HOST_RE.fullmatch(s) or s.endswith((".local",".internal",".localhost",".test",".invalid",".onion",".home",".arpa")):raise Rejected("HOST_NOT_ALLOWED")
    return s
def allowlist(hosts):
    if not isinstance(hosts,(tuple,list,set)) or not 1<=len(hosts)<=8:raise Rejected("ALLOWLIST_REQUIRED")
    return frozenset(host_name(h) for h in hosts)
def canonical(url,allowed):
    if not isinstance(url,str) or not 1<=len(url)<=MAX_URL or not url.isascii() or any(ord(c)<=32 or ord(c)==127 or c=="\\" for c in url):raise Rejected("INVALID_URL")
    try:
        p=urlsplit(url)
        if p.scheme!="https" or p.username is not None or p.password is not None or p.port not in (None,443) or p.query or p.fragment:raise Rejected("HTTPS_NO_QUERY_ONLY")
        h=host_name(p.hostname)
        if h not in allowed or p.netloc.lower() not in (h,h+":443"):raise Rejected("HOST_NOT_ALLOWED")
        path=p.path or "/"
        # Narrow path grammar; ambiguous, percent-encoded, query and special
        # routing components are outside the pilot.
        if not re.fullmatch(r"/[A-Za-z0-9._~/-]*",path) or "//" in path or any(x in (".","..") for x in path.split("/")):raise Rejected("INVALID_PATH")
        return urlunsplit(("https",h,path,"",""))
    except (ValueError,UnicodeError) as e:
        if isinstance(e,Rejected):raise
        raise Rejected("INVALID_URL") from e
def public_ipv4(s):
    try:
        a=ipaddress.IPv4Address(s)
        return a.is_global and not (a.is_multicast or a.is_reserved or a.is_loopback or a.is_link_local or a.is_unspecified)
    except ValueError:return False
def resolve(h):
    rows=socket.getaddrinfo(h,443,socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP)
    ips=sorted({x[4][0] for x in rows})
    if not ips or not all(public_ipv4(ip) for ip in ips):raise Rejected("DNS_NON_PUBLIC_OR_EMPTY")
    return ips[0]
class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,ip):
        if not public_ipv4(ip):raise Rejected("NON_PUBLIC_IP")
        super().__init__(host,443,timeout=5,context=ssl.create_default_context());self.ip=ip
    def connect(self):
        # Numeric IPv4 socket: no second DNS lookup, proxy, tunnel or fallback.
        s=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        try:
            s.settimeout(self.timeout);s.connect((self.ip,443))
            self.sock=self._context.wrap_socket(s,server_hostname=self.host)
        except BaseException:s.close();raise
def transport(url,limit):
    p=urlsplit(url);h=p.hostname
    if not 0<limit<=MAX_BODY:raise Rejected("BODY_LIMIT")
    ip=resolve(h);con=PinnedHTTPS(h,ip)
    try:
        con.request("GET",p.path,headers={"User-Agent":AGENT,"Accept":"text/html,text/plain;q=0.9","Accept-Encoding":"identity","Connection":"close"})
        r=con.getresponse()
        # Explicit redirect handling in caller; never interpret redirect body.
        if r.status in (301,302,303,307,308):
            locs=r.headers.get_all("Location",[])
            if len(locs)!=1:raise Rejected("REDIRECT_INVALID")
            return r.status,{"location":locs[0]},b""
        if r.status!=200:return r.status,{},b""
        for k in ("Content-Type","Content-Length","Content-Encoding","Transfer-Encoding"):
            if len(r.headers.get_all(k,[]))>1:raise Rejected("AMBIGUOUS_HEADER")
        encoding=r.getheader("Content-Encoding","identity").strip().lower()
        if encoding!="identity":raise Rejected("ENCODING_UNSUPPORTED")
        length=r.getheader("Content-Length")
        te=r.getheader("Transfer-Encoding")
        if te and (te.strip().lower()!="chunked" or length is not None):raise Rejected("AMBIGUOUS_LENGTH")
        if length is not None and (not length.isascii() or not length.isdecimal() or len(length)>10 or int(length)>limit):raise Rejected("BODY_LIMIT")
        ct=r.getheader("Content-Type","").strip().lower()
        if ct.split(";",1)[0].strip() not in ("text/html","text/plain"):raise Rejected("MEDIA_UNSUPPORTED")
        body=r.read(limit+1)
        if len(body)>limit or (length is not None and len(body)!=int(length)):raise Rejected("BODY_LIMIT_OR_TRUNCATED")
        return r.status,{"content-type":ct,"x-robots-tag":",".join(r.headers.get_all("X-Robots-Tag",[]))},body
    finally:con.close()
def bounded_transport(url,limit):
    # A separate worker imposes a hard per-request wall-clock limit, including DNS
    # resolution and TLS/header slow-drip. The only invocation path is a canonical URL.
    try:
        result=subprocess.run([sys.executable,str(Path(__file__).resolve()),"worker",url,str(limit)],capture_output=True,timeout=15,check=False)
        if result.returncode or len(result.stdout)>MAX_BODY*3:raise Rejected("TRANSPORT_FAILED")
        obj=json.loads(result.stdout);return obj["status"],obj["headers"],bytes.fromhex(obj["body"])
    except (subprocess.TimeoutExpired,OSError,ValueError,KeyError,TypeError) as e:raise Rejected("TRANSPORT_FAILED") from e
def worker():
    # Direct use of the internal worker is still constrained to public HTTPS,
    # and makes one request only. Crawl policy is enforced by Navigator.
    url=sys.argv[2];h=urlsplit(url).hostname
    url=canonical(url,allowlist([h]));limit=int(sys.argv[3])
    status,headers,body=transport(url,limit)
    print(json.dumps({"status":status,"headers":headers,"body":body.hex()},separators=(",",":")))
class Navigator:
    def __init__(self,hosts,request=bounded_transport,clock=time.monotonic,sleep=time.sleep):
        self.allowed=allowlist(hosts);self.request=request;self.clock=clock;self.sleep=sleep;self.last={};self.robots={};self.requests=0
    def _get(self,url,limit,delay=1):
        url=canonical(url,self.allowed);host=urlsplit(url).hostname
        if self.requests>=36:raise Rejected("REQUEST_BUDGET")
        remaining=delay-(self.clock()-self.last.get(host,-1e9))
        if remaining>0:self.sleep(remaining)
        self.requests+=1
        try:return self.request(url,limit)
        finally:self.last[host]=self.clock()
    def policy(self,host):
        if host not in self.robots:
            self.robots[host]=None # failures stay denied
            status,headers,body=self._get("https://"+host+"/robots.txt",MAX_ROBOTS)
            if status==404:
                self.robots[host]=((),1)
            elif status==200 and headers.get("content-type","").split(";",1)[0].strip()=="text/plain":
                # Parser is intentionally conservative about unsupported
                # wildcard/end-anchor rules: deny the entire host, not bypass them.
                # Any disallow prefix from any group applies; allow never overrides.
                raw=body.decode("utf-8-sig",errors="strict")
                if any(c=="\x00" for c in raw):raise Rejected("ROBOTS_UNSUPPORTED")
                denied=[];delay=1
                for line in raw.splitlines():
                    directive=line.split("#",1)[0].strip()
                    if not directive:continue
                    key,sep,value=directive.partition(":")
                    if not sep or key.strip().lower() not in {"user-agent","allow","disallow","crawl-delay","request-rate","sitemap"}:raise Rejected("ROBOTS_UNSUPPORTED")
                    if key.strip().lower() in {"allow","disallow"} and ("*" in value or "$" in value or "%" in value or not value.isascii()):raise Rejected("ROBOTS_UNSUPPORTED")
                    if key.strip().lower()=="disallow" and value.strip():
                        if not value.strip().startswith("/"):raise Rejected("ROBOTS_UNSUPPORTED")
                        denied.append(value.strip())
                    if key.strip().lower()=="crawl-delay":
                        try:
                            v=float(value.strip())
                            if not math.isfinite(v) or v<0:raise ValueError()
                            delay=max(delay,v)
                        except ValueError:raise Rejected("ROBOTS_UNSUPPORTED")
                    if key.strip().lower()=="request-rate":raise Rejected("ROBOTS_UNSUPPORTED")
                if not 1<=delay<=5:raise Rejected("ROBOTS_DELAY_UNSUPPORTED")
                self.robots[host]=(tuple(denied),delay)
        return self.robots[host]
    def fetch(self,url):
        original=canonical(url,self.allowed);url=original;chain=[];seen=set()
        for _ in range(MAX_REDIRECTS+1):
            if url in seen:raise Rejected("REDIRECT_LOOP")
            seen.add(url);host=urlsplit(url).hostname
            policy=self.policy(host)
            if policy is None or any(urlsplit(url).path.casefold().startswith(d.casefold()) for d in policy[0]):raise Rejected("ROBOTS_DENIED")
            status,headers,body=self._get(url,MAX_BODY,policy[1])
            if status in (301,302,303,307,308):
                location=headers.get("location","")
                if not location or not location.isascii() or any(ord(c)<=32 or ord(c)==127 or c=="\\" for c in location):raise Rejected("REDIRECT_INVALID")
                chain.append(url);url=canonical(urljoin(url,location),self.allowed);continue
            if status!=200:raise Rejected("HTTP_NOT_OK")
            return {"requested_url":original,"url":url,"redirects":chain,"content_type":headers["content-type"],"robots_tag":headers.get("x-robots-tag",""),"body":body}
        raise Rejected("REDIRECT_LIMIT")
if __name__=="__main__":
    try:
        if len(sys.argv)!=4 or sys.argv[1]!="worker":raise Rejected("INVALID_WORKER")
        worker()
    except Exception:sys.exit(2)
