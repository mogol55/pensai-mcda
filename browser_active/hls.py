"""Conservative HTTPS HLS VOD subset: finite, clear MPEG-TS media playlists.
No master playlists, live streams, keys, byte ranges, external origins or DRM.
"""
import re,time
from urllib.parse import urlsplit,urljoin
from engine import address,PinnedHTTPS,resolve,AGENT,NavError
MAX_PLAYLIST=128*1024
MAX_SEGMENTS=60
MAX_SEGMENT=8*1024*1024
MAX_TOTAL=128*1024*1024
MAX_SECONDS=120
PLAYLIST_TYPES={"application/vnd.apple.mpegurl","application/x-mpegurl","audio/mpegurl"}
def playlist(raw,url):
    if len(raw)>MAX_PLAYLIST:raise NavError("HLS_PLAYLIST_LIMITE")
    try:lines=raw.decode("utf-8-sig","strict").splitlines()
    except UnicodeError as e:raise NavError("HLS_PLAYLIST_NON_VALIDA") from e
    if not lines or lines[0]!="#EXTM3U":raise NavError("HLS_PLAYLIST_NON_VALIDA")
    origin=urlsplit(address(url)).hostname; segments=[];duration=0;pending=False;ended=False
    for rawline in lines[1:]:
        line=rawline.strip()
        if not line:continue
        if ended:raise NavError("HLS_DOPO_ENDLIST")
        if line.startswith("#EXTINF:"):
            m=re.fullmatch(r"#EXTINF:(\d{1,3}(?:\.\d{1,6})?),[^\r\n]*",line)
            if pending or not m:raise NavError("HLS_DURATA_NON_VALIDA")
            val=float(m.group(1))
            if not 0<val<=30:raise NavError("HLS_DURATA_NON_VALIDA")
            duration+=val;pending=True
        elif line=="#EXT-X-ENDLIST":
            if pending:raise NavError("HLS_SEGMENTO_MANCANTE")
            ended=True
        elif re.fullmatch(r"#EXT-X-(?:VERSION|TARGETDURATION|MEDIA-SEQUENCE):\d{1,8}",line) or line in ("#EXT-X-PLAYLIST-TYPE:VOD","#EXT-X-INDEPENDENT-SEGMENTS"):
            if pending:raise NavError("HLS_TAG_NON_SUPPORTATO")
        elif line.startswith("#"):raise NavError("HLS_TAG_NON_SUPPORTATO")
        else:
            if not pending or len(segments)>=MAX_SEGMENTS or duration>MAX_SECONDS:raise NavError("HLS_LIMITE_O_SEGMENTO_NON_VALIDO")
            if any(ord(c)<32 or ord(c)==127 or c=="\\" for c in line):raise NavError("HLS_URL_NON_VALIDO")
            target=address(urljoin(url,line))
            if urlsplit(target).hostname!=origin:raise NavError("HLS_ALTRO_DOMINIO")
            if target in segments:raise NavError("HLS_SEGMENTO_DUPLICATO")
            segments.append(target);pending=False
    if not ended or not segments or pending:raise NavError("HLS_SOLO_VOD_FINITO")
    return segments

def get(url,types,cap):
    p=urlsplit(address(url));conn=PinnedHTTPS(p.hostname,resolve(p.hostname))
    try:
        conn.request("GET",p.path+("?" + p.query if p.query else ""),headers={"User-Agent":AGENT,"Accept":", ".join(sorted(types)),"Accept-Encoding":"identity","Connection":"close"})
        r=conn.getresponse()
        if r.status!=200:raise NavError("HLS_HTTP_"+str(r.status))
        for key in ("Content-Type","Content-Length","Content-Encoding","Transfer-Encoding"):
            if len(r.headers.get_all(key,[]))>1:raise NavError("HLS_HEADER_AMBIGUO")
        ct=r.getheader("Content-Type","").split(";")[0].strip().lower()
        if ct not in types or r.getheader("Content-Encoding","identity").strip().lower()!="identity":raise NavError("HLS_MIME_NON_VALIDO")
        size=r.getheader("Content-Length");te=r.getheader("Transfer-Encoding")
        if te and (te.strip().lower()!="chunked" or size is not None):raise NavError("HLS_HEADER_AMBIGUO")
        if size is not None and (not size.isascii() or not size.isdecimal() or len(size)>9 or int(size)>cap):raise NavError("HLS_DIMENSIONE_NON_VALIDA")
        data=r.read(cap+1)
        if not 0<len(data)<=cap or (size is not None and len(data)!=int(size)):raise NavError("HLS_DIMENSIONE_NON_VALIDA")
        return data
    finally:conn.close()

def ts(data):
    # Check every 188-byte packet, not only the first magic byte.
    if len(data)<188*3 or len(data)%188 or any(data[i]!=0x47 for i in range(0,len(data),188)):
        raise NavError("HLS_MPEG_TS_NON_VALIDO")
    return data

def pump(url,output,fetch=get,clock=time.monotonic):
    start=clock();total=0
    raw=fetch(url,PLAYLIST_TYPES,MAX_PLAYLIST)
    if b"#EXT-X-STREAM-INF:" in raw:
        selected=master(raw,url)
        if clock()-start>=MAX_SECONDS:raise NavError("HLS_TEMPO_LIMITE")
        urls=playlist(fetch(selected,PLAYLIST_TYPES,MAX_PLAYLIST),selected)
    else:urls=playlist(raw,url)
    for u in urls:
        if clock()-start>=MAX_SECONDS:raise NavError("HLS_TEMPO_LIMITE")
        data=ts(fetch(u,{"video/mp2t"},min(MAX_SEGMENT,MAX_TOTAL-total)))
        total+=len(data)
        if total>MAX_TOTAL or clock()-start>=MAX_SECONDS:raise NavError("HLS_LIMITE")
        output.write(data);output.flush()
    return total

def master(raw,url):
    """Restricted master playlist, select a single bounded rendition.
    No alternative audio, subtitles, nested master, or adaptive switching.
    """
    if len(raw)>MAX_PLAYLIST:raise NavError("HLS_PLAYLIST_LIMITE")
    try:lines=raw.decode("utf-8-sig","strict").splitlines()
    except UnicodeError as e:raise NavError("HLS_MASTER_NON_VALIDO") from e
    if not lines or lines[0]!="#EXTM3U":raise NavError("HLS_MASTER_NON_VALIDO")
    origin=urlsplit(address(url)).hostname;variants=[];pending=None
    for line in (x.strip() for x in lines[1:]):
        if not line:continue
        if line.startswith("#EXT-X-STREAM-INF:"):
            if pending is not None:raise NavError("HLS_MASTER_NON_VALIDO")
            # Deliberately only accept simple attributes without quoted comma
            # lists or media rendition groups.
            fields=line.split(":",1)[1].split(",");values={}
            for f in fields:
                k,sep,v=f.partition("=")
                if not sep or k in values or k not in ("BANDWIDTH","AVERAGE-BANDWIDTH","RESOLUTION","FRAME-RATE"):raise NavError("HLS_MASTER_ATTRIBUTO_NON_SUPPORTATO")
                if not re.fullmatch(r"[0-9x.]{1,16}",v):raise NavError("HLS_MASTER_ATTRIBUTO_NON_VALIDO")
                values[k]=v
            b=values.get("BANDWIDTH","")
            if not re.fullmatch(r"[1-9][0-9]{0,8}",b):raise NavError("HLS_MASTER_BANDWIDTH_NON_VALIDO")
            pending=int(b)
        elif re.fullmatch(r"#EXT-X-VERSION:\d{1,8}",line) or line=="#EXT-X-INDEPENDENT-SEGMENTS":
            if pending is not None:raise NavError("HLS_MASTER_NON_VALIDO")
        elif line.startswith("#"):raise NavError("HLS_MASTER_TAG_NON_SUPPORTATO")
        else:
            if pending is None or len(variants)>=8 or any(ord(c)<32 or ord(c)==127 or c=="\\" for c in line):raise NavError("HLS_MASTER_NON_VALIDO")
            target=address(urljoin(url,line))
            if urlsplit(target).hostname!=origin or target==address(url) or any(t==target for _,t in variants):raise NavError("HLS_MASTER_ORIGINE_O_CICLO")
            variants.append((pending,target));pending=None
    if pending is not None or not variants:raise NavError("HLS_MASTER_NON_VALIDO")
    return min(variants)[1]
