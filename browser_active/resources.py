"""Extended resource transfer, built on the frozen autonomous TLS/IP transport."""
import base64,hashlib,json,subprocess,sys,zlib,os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from engine import address,resolve,PinnedHTTPS,NavError,AGENT,REDIRECTS

RASTER={"image/png","image/jpeg","image/gif","image/webp","image/bmp"}
DOC={"text/html","application/xhtml+xml","text/plain","application/pdf"}
MEDIA={"audio/mpeg","audio/ogg","audio/wav","audio/x-wav","audio/mp4","video/mp4","video/webm","video/ogg"}
ACCEPT={
 "page": (DOC|RASTER|MEDIA,8*1024*1024,"text/html,application/xhtml+xml,application/pdf,text/plain,image/png,image/jpeg,image/gif,image/webp,video/mp4;q=0.6,audio/mpeg;q=0.6"),
 "image": (RASTER,4*1024*1024,"image/png,image/jpeg,image/gif,image/webp,image/bmp"),
 "css": ({"text/css"},256*1024,"text/css"),
 "script": ({"text/javascript","application/javascript"},24*1024,"text/javascript,application/javascript"),
 "download": (DOC|RASTER|MEDIA|{"text/csv","application/zip","application/octet-stream","application/json"},16*1024*1024,"*/*"),
 "media": (MEDIA,16*1024*1024,"video/mp4,video/webm,video/ogg,audio/mpeg,audio/ogg,audio/wav,audio/mp4"),
}
@dataclass(frozen=True)
class Resource:
    url:str
    requested:str
    redirects:list
    content_type:str
    body:bytes
    robots:str=""
    csp:str=""
    @property
    def media(self):return self.content_type.split(";",1)[0].strip().lower()
    @property
    def digest(self):return hashlib.sha256(self.body).hexdigest()

def validate_request(url,kind,origin=None):
    if kind not in ACCEPT:raise NavError("TIPO_RISORSA_NON_VALIDO")
    url=address(url)
    if kind in {"image","css","script"} and not origin:raise NavError("ORIGINE_RICHIESTA")
    if origin and urlsplit(address(origin)).hostname!=urlsplit(url).hostname:raise NavError("RISORSA_ALTRO_DOMINIO")
    return url

def unpack_gzip(raw,cap):
    try:
        d=zlib.decompressobj(16+zlib.MAX_WBITS);body=d.decompress(raw,cap+1)
        if len(body)>cap or not d.eof or d.unconsumed_tail or d.unused_data:raise NavError("GZIP_LIMITE_O_NON_VALIDO")
        return body
    except zlib.error as e:raise NavError("GZIP_NON_VALIDO") from e

def single(url,kind,origin=None):
    url=validate_request(url,kind,origin);p=urlsplit(url)
    allowed,cap,accept=ACCEPT[kind];c=PinnedHTTPS(p.hostname,resolve(p.hostname))
    try:
        c.request("GET",p.path+("?" + p.query if p.query else ""),
                  headers={"User-Agent":AGENT,"Accept":accept,"Accept-Encoding":"gzip, identity","Connection":"close"})
        r=c.getresponse()
        if r.status in REDIRECTS:
            loc=r.headers.get_all("Location",[])
            if len(loc)!=1:raise NavError("REDIRECT_NON_VALIDO")
            return r.status,{"location":loc[0]},b""
        if r.status!=200:return r.status,{},b""
        for k in ("Content-Type","Content-Length","Content-Encoding","Transfer-Encoding"):
            if len(r.headers.get_all(k,[]))>1:raise NavError("HEADER_AMBIGUO")
        ct=r.getheader("Content-Type","").strip().lower()
        if ct.split(";",1)[0].strip() not in allowed:raise NavError("FORMATO_NON_SUPPORTATO")
        enc=r.getheader("Content-Encoding","identity").strip().lower()
        if enc not in {"identity","gzip"}:raise NavError("COMPRESSIONE_NON_SUPPORTATA")
        length=r.getheader("Content-Length");te=r.getheader("Transfer-Encoding")
        if te and (te.strip().lower()!="chunked" or length is not None):raise NavError("LUNGHEZZA_AMBIGUA")
        if length is not None and (not length.isascii() or not length.isdecimal() or len(length)>10 or int(length)>cap):
            raise NavError("RISORSA_TROPPO_GRANDE")
        raw=r.read(cap+1)
        if len(raw)>cap or (length is not None and len(raw)!=int(length)):raise NavError("RISORSA_INCOMPLETA_O_TROPPO_GRANDE")
        body=unpack_gzip(raw,cap) if enc=="gzip" else raw
        return 200,{"content-type":ct,"x-robots-tag":",".join(r.headers.get_all("X-Robots-Tag",[])),"csp":("; ".join(r.headers.get_all("Content-Security-Policy",[]))[:8192] or "CSP_PRESENTE") if r.headers.get_all("Content-Security-Policy",[]) else ""},body
    finally:c.close()

def bounded_get(url,kind,origin=None):
    cap=ACCEPT[kind][1]
    try:
        job=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker"],
            input=json.dumps([url,kind,origin]).encode(),capture_output=True,timeout=22,check=False)
        if job.returncode or len(job.stdout)>cap*2+4096:raise NavError("TRASPORTO_RISORSA_FALLITO")
        obj=json.loads(job.stdout)
        if "error" in obj:raise NavError(obj["error"])
        body=base64.b64decode(obj["body"],validate=True)
        if len(body)>cap:raise NavError("RISORSA_TROPPO_GRANDE")
        return obj["status"],obj["headers"],body
    except subprocess.TimeoutExpired as e:raise NavError("TEMPO_SCADUTO") from e
    except NavError:raise
    except (OSError,ValueError,TypeError,KeyError) as e:raise NavError("TRASPORTO_RISORSA_FALLITO") from e

def fetch(url,kind="page",origin=None,get=bounded_get):
    initial=validate_request(url,kind,origin);current=initial;seen=set();chain=[]
    for _ in range(4):
        if current in seen:raise NavError("REDIRECT_CICLICO")
        seen.add(current);code,headers,body=get(current,kind,origin)
        if code in REDIRECTS:
            raw=headers.get("location","")
            if not isinstance(raw,str) or not raw or any(ord(c)<32 or ord(c)==127 or c=="\\" for c in raw):raise NavError("REDIRECT_NON_VALIDO")
            target=address(urljoin(current,raw))
            if urlsplit(target).hostname!=urlsplit(initial).hostname:
                if kind in {"image","css","script"}:raise NavError("RISORSA_ALTRO_DOMINIO")
                raise NavError("REDIRECT_ALTRO_DOMINIO",target)
            chain.append(current);current=target;continue
        if code!=200:raise NavError("HTTP_"+str(code))
        ct=headers.get("content-type","");allowed,cap,_=ACCEPT[kind]
        if ct.split(";",1)[0].strip().lower() not in allowed or len(body)>cap:raise NavError("FORMATO_O_DIMENSIONE_NON_SUPPORTATI")
        return Resource(current,initial,chain,ct,body,headers.get("x-robots-tag",""),headers.get("csp",""))
    raise NavError("TROPPI_REDIRECT")

if __name__=="__main__":
    try:
        if sys.argv[1:]!=["--worker"]:raise NavError("WORKER_NON_VALIDO")
        url,kind,origin=json.loads(sys.stdin.buffer.read(20000))
        code,headers,body=single(url,kind,origin)
        result={"status":code,"headers":headers,"body":base64.b64encode(body).decode()}
    except NavError as e:result={"error":e.code}
    except Exception:result={"error":"RETE_O_TLS_NON_DISPONIBILI"}
    print(json.dumps(result,separators=(",",":")))
