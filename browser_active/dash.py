"""Finite clear DASH SegmentList/fMP4 subset, no external origin or DRM."""
import re,struct,time,xml.etree.ElementTree as ET
from urllib.parse import urlsplit,urljoin
from engine import address,NavError
from hls import get,MAX_PLAYLIST,MAX_SEGMENTS,MAX_SEGMENT,MAX_TOTAL,MAX_SECONDS
NS="{urn:mpeg:dash:schema:mpd:2011}"
MANIFEST={"application/dash+xml"}
MEDIA={"video/mp4","audio/mp4","video/iso.segment","audio/iso.segment"}
def manifest(raw,url):
    if not 0<len(raw)<=MAX_PLAYLIST:raise NavError("DASH_MANIFEST_LIMITE")
    try:
        text=raw.decode("utf-8-sig")
        if "<!" in text:raise NavError("DASH_XML_NON_SUPPORTATO")
        root=ET.fromstring(text)
    except (UnicodeError,ET.ParseError) as e:raise NavError("DASH_XML_NON_VALIDO") from e
    allowed={"MPD","Period","AdaptationSet","Representation","SegmentList","Initialization","SegmentURL"}
    if any(n.tag not in {NS+k for k in allowed} or len(n.attrib)>16 or (n.text or "").strip() or (n.tail or "").strip() for n in root.iter()):raise NavError("DASH_ELEMENTO_NON_SUPPORTATO")
    def one(parent,tag):
        if len(parent)!=1 or parent[0].tag!=NS+tag:raise NavError("DASH_STRUTTURA_NON_SUPPORTATA")
        return parent[0]
    def attrs(n,allowed):
        if set(n.attrib)-set(allowed.split()):raise NavError("DASH_ATTRIBUTO_NON_SUPPORTATO")
    if root.tag!=NS+"MPD" or root.get("type","static")!="static":raise NavError("DASH_SOLO_STATICO")
    attrs(root,"type mediaPresentationDuration minBufferTime profiles")
    dur=re.fullmatch(r"PT(\d{1,3}(?:\.\d{1,3})?)S",root.get("mediaPresentationDuration",""))
    if not dur or not 0<float(dur[1])<=MAX_SECONDS:raise NavError("DASH_DURATA_NON_VALIDA")
    period=one(root,"Period");attrs(period,"id start")
    if period.get("start","PT0S")!="PT0S":raise NavError("DASH_PERIODO_NON_SUPPORTATO")
    adaptation=one(period,"AdaptationSet");attrs(adaptation,"id mimeType contentType segmentAlignment")
    rep=one(adaptation,"Representation");attrs(rep,"id bandwidth mimeType codecs width height frameRate audioSamplingRate")
    if rep.get("mimeType",adaptation.get("mimeType","")) not in {"video/mp4","audio/mp4"}:raise NavError("DASH_MIME_NON_VALIDO")
    sl=one(rep,"SegmentList");attrs(sl,"timescale duration startNumber")
    scale=sl.get("timescale","1");duration=sl.get("duration","")
    if not re.fullmatch(r"[1-9]\d{0,8}",scale) or not re.fullmatch(r"[1-9]\d{0,8}",duration):raise NavError("DASH_DURATA_NON_VALIDA")
    if not 2<=len(sl)<=MAX_SEGMENTS+1 or (len(sl)-1)*int(duration)/int(scale)>MAX_SECONDS:raise NavError("DASH_LIMITE")
    origin=urlsplit(address(url)).hostname
    def target(val):
        if not val or any(ord(c)<32 or ord(c)==127 or c=="\\" for c in val):raise NavError("DASH_URL_NON_VALIDO")
        dst=address(urljoin(url,val))
        if urlsplit(dst).hostname!=origin:raise NavError("DASH_ALTRO_DOMINIO")
        return dst
    if sl[0].tag!=NS+"Initialization" or len(sl[0]):raise NavError("DASH_INIT_MANCANTE")
    attrs(sl[0],"sourceURL");init=target(sl[0].get("sourceURL"))
    out=[]
    for node in sl[1:]:
        if node.tag!=NS+"SegmentURL" or len(node):raise NavError("DASH_SEGMENTO_NON_VALIDO")
        attrs(node,"media");u=target(node.get("media"))
        if u==init or u in out:raise NavError("DASH_SEGMENTO_DUPLICATO")
        out.append(u)
    return init,out

def boxes(data,init):
    # Parse top-level box lengths, reject malformed/unknown boxes. This is
    # not a full ISO BMFF validator, native decoder remains confined.
    allowed={b"ftyp",b"moov",b"free",b"skip"} if init else {b"styp",b"sidx",b"moof",b"mdat",b"free",b"emsg",b"prft"}
    kinds=[];i=0
    while i<len(data):
        if len(data)-i<8 or len(kinds)>=4096:raise NavError("DASH_BOX_NON_VALIDO")
        n,kind=struct.unpack_from(">I4s",data,i);head=8
        if n==1:
            if len(data)-i<16:raise NavError("DASH_BOX_NON_VALIDO")
            n=struct.unpack_from(">Q",data,i+8)[0];head=16
        if n<head or n>len(data)-i or kind not in allowed:raise NavError("DASH_BOX_NON_VALIDO")
        kinds.append(kind);i+=n
    if init:
        if kinds.count(b"ftyp")!=1 or kinds.count(b"moov")!=1 or kinds[0]!=b"ftyp":raise NavError("DASH_INIT_NON_VALIDO")
        if any(x in data for x in (b"pssh",b"encv",b"enca",b"tenc")):raise NavError("DASH_PROTEZIONE_NON_SUPPORTATA")
    elif b"moof" not in kinds or b"mdat" not in kinds or kinds.index(b"mdat")<kinds.index(b"moof"):raise NavError("DASH_FRAGMENT_NON_VALIDO")
    return data

def pump(url,output,fetch=get,clock=time.monotonic):
    start=clock();total=0
    init,segments=manifest(fetch(url,MANIFEST,MAX_PLAYLIST),url)
    for i,u in enumerate([init]+segments):
        if clock()-start>=MAX_SECONDS:raise NavError("DASH_TEMPO_LIMITE")
        data=boxes(fetch(u,MEDIA,min(MAX_SEGMENT,MAX_TOTAL-total)),i==0)
        total+=len(data)
        if total>MAX_TOTAL or clock()-start>=MAX_SECONDS:raise NavError("DASH_LIMITE")
        output.write(data);output.flush()
    return total
