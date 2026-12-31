"""Opt-in same-origin PNG loading, bounded pure Python raster conversion (no native PNG parser)."""
import binascii,struct,zlib,subprocess,sys,json
from pathlib import Path
from urllib.parse import urlsplit
from engine import address,resolve,PinnedHTTPS,NavError,AGENT
CAP=1024*1024
PIXELS=800*800

def fail():raise NavError("PNG_NON_SUPPORTATO_O_NON_VALIDO")
def ppm(raw):
    if len(raw)>CAP or not raw.startswith(b"\x89PNG\r\n\x1a\n"):fail()
    pos=8;header=None;data=[];ended=False
    while pos+12<=len(raw):
        n=struct.unpack_from(">I",raw,pos)[0];kind=raw[pos+4:pos+8];end=pos+12+n
        if n>CAP or end>len(raw):fail()
        body=raw[pos+8:pos+8+n]
        if binascii.crc32(kind+body)&0xffffffff!=struct.unpack_from(">I",raw,pos+8+n)[0]:fail()
        if header is None and kind!=b"IHDR":fail()
        if kind==b"IHDR":
            if header is not None or n!=13:fail()
            header=struct.unpack(">IIBBBBB",body)
            w,h,depth,color,comp,filt,interlace=header
            if not (1<=w<=800 and 1<=h<=800 and w*h<=PIXELS and depth==8 and color in (0,2,4,6) and comp==filt==interlace==0):fail()
        elif kind==b"IDAT":data.append(body)
        elif kind==b"IEND":
            if n or end!=len(raw):fail()
            ended=True;break
        elif kind in (b"tRNS",b"PLTE") or kind[:1].isupper():fail()
        pos=end
    if not ended or not data or not header:fail()
    w,h,depth,color,*_=header
    bpp={0:1,2:3,4:2,6:4}[color];stride=w*bpp;expected=(stride+1)*h
    try:
        de=zlib.decompressobj();decoded=de.decompress(b"".join(data),expected+1)
        if len(decoded)!=expected or not de.eof or de.unconsumed_tail or de.unused_data:fail()
    except zlib.error:fail()
    out=bytearray();last=bytearray(stride);idx=0
    for _ in range(h):
        mode=decoded[idx];idx+=1;row=bytearray(decoded[idx:idx+stride]);idx+=stride
        if mode>4:fail()
        for i in range(stride):
            a=row[i-bpp] if i>=bpp else 0;b=last[i];c=last[i-bpp] if i>=bpp else 0
            if mode==1:x=a
            elif mode==2:x=b
            elif mode==3:x=(a+b)//2
            elif mode==4:
                p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
                x=a if pa<=pb and pa<=pc else b if pb<=pc else c
            else:x=0
            row[i]=(row[i]+x)&255
        for i in range(0,stride,bpp):
            if color in (0,4):r=g=b=row[i];alpha=row[i+1] if color==4 else 255
            else:r,g,b=row[i:i+3];alpha=row[i+3] if color==6 else 255
            out.extend((v*alpha+255*(255-alpha))//255 for v in (r,g,b))
        last=row
    return f"P6\n{w} {h}\n255\n".encode()+out

def fetch(url,origin):
    url=address(url);origin=address(origin);p=urlsplit(url)
    if p.hostname!=urlsplit(origin).hostname:raise NavError("IMMAGINE_ALTRO_DOMINIO")
    con=PinnedHTTPS(p.hostname,resolve(p.hostname))
    try:
        con.request("GET",p.path+("?" + p.query if p.query else ""),headers={"User-Agent":AGENT,"Accept":"image/png","Accept-Encoding":"identity","Connection":"close"})
        r=con.getresponse()
        if r.status!=200:raise NavError("IMMAGINE_HTTP_"+str(r.status))
        for name in ("Content-Type","Content-Length","Content-Encoding","Transfer-Encoding"):
            if len(r.headers.get_all(name,[]))>1:fail()
        if r.getheader("Content-Type","").split(";")[0].strip().lower()!="image/png" or r.getheader("Content-Encoding","identity").strip().lower()!="identity":fail()
        length=r.getheader("Content-Length");te=r.getheader("Transfer-Encoding")
        if te and (te.strip().lower()!="chunked" or length is not None):fail()
        if length is not None and (not length.isascii() or not length.isdecimal() or len(length)>10 or int(length)>CAP):fail()
        raw=r.read(CAP+1)
        if len(raw)>CAP or (length is not None and len(raw)!=int(length)):fail()
        return ppm(raw)
    finally:con.close()

def bounded_png(url,origin):
    try:
        r=subprocess.run([sys.executable,str(Path(__file__).resolve()),"--worker"],input=json.dumps([url,origin]).encode(),
                         capture_output=True,timeout=18,check=False)
        if r.returncode or not r.stdout.startswith(b"P6\n") or len(r.stdout)>PIXELS*3+80:raise NavError("IMMAGINE_NON_DISPONIBILE")
        return r.stdout
    except (OSError,subprocess.TimeoutExpired) as e:raise NavError("IMMAGINE_NON_DISPONIBILE") from e
if __name__=="__main__":
    try:
        if sys.argv[1:]!=["--worker"]:fail()
        url,origin=json.loads(sys.stdin.buffer.read(20000))
        sys.stdout.buffer.write(fetch(url,origin))
    except Exception:sys.exit(2)
