"""Small, bounded HTML-to-native-styled-text engine; never executes page code."""
from dataclasses import dataclass,field
from html.parser import HTMLParser
import re,hashlib,datetime as dt,unicodedata
from urllib.parse import urljoin,urlsplit
from engine import NavError,address,request,decode,clean,bounded

MAX_CHARS=160000
MAX_SPANS=4000
SKIP={"head","title","script","style","iframe","frame","object","embed","svg","math","template","noscript","form","textarea","button","select","video","audio","canvas"}
VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr","frame"}
BLOCK={"p","div","section","article","main","h1","h2","h3","h4","h5","h6","ul","ol","li","table","tr","blockquote","pre","header","footer","nav","aside","hr","br"}
COLORS={"black":"#202b38","navy":"#193e66","blue":"#2457a5","green":"#137454","red":"#9d2538","purple":"#6943a0","teal":"#166a70","gray":"#576574","grey":"#576574"}
@dataclass(frozen=True)
class Span:
    text:str
    role:str="normal"
    bold:bool=False
    italic:bool=False
    color:str=""
    link:str=""
    image:str=""
@dataclass
class Page:
    title:str
    url:str=""
    spans:list=field(default_factory=list)
    digest:str=""
    bytes_received:int=0
    received:str=""
    restrictions:list=field(default_factory=list)
    redirects:list=field(default_factory=list)
    kind:str="web"
    @property
    def text(self):return "".join(s.text for s in self.spans)

def safe_link(base,href):
    if not isinstance(href,str) or not href or href.startswith("#"):return ""
    try:
        # urljoin first: non-HTTPS schemes are rejected before normalization.
        u=urljoin(base,href)
        if urlsplit(u).scheme.lower()!="https":return ""
        return address(u)
    except (NavError,ValueError,UnicodeError):return ""

def flags(style):
    out={}
    if not isinstance(style,str):return out
    for part in style[:2048].split(";"):
        key,sep,val=part.partition(":")
        if not sep:continue
        key=key.strip().lower();val=val.strip().lower()
        if key=="display" and val=="none" or key=="visibility" and val=="hidden":out["hidden"]=True
        if key=="font-weight" and val in {"bold","600","700","800","900"}:out["bold"]=True
        if key=="font-style" and val=="italic":out["italic"]=True
        if key=="color":
            if val in COLORS:out["color"]=COLORS[val]
            elif re.fullmatch(r"#[0-9a-f]{6}",val):
                # Prevent page styling from hiding text against white.
                r,g,b=(int(val[i:i+2],16) for i in (1,3,5))
                if (r*299+g*587+b*114)/1000<155:out["color"]=val
    return out

class Renderer(HTMLParser):
    def __init__(self,base):
        super().__init__(convert_charrefs=True)
        self.base=base;self.stack=[];self.spans=[];self.title=[];self.length=0;self.restrictions=[];self.pending_space=False;self.images=0
    def hidden(self):return any(f.get("hidden") for _,f in self.stack)
    def state(self):
        info={}
        for _,f in self.stack:
            info.update(f)
        return info
    def emit(self,text,**extra):
        if not text or self.length>=MAX_CHARS or len(self.spans)>=MAX_SPANS:return
        info=self.state();info.update(extra)
        text=text[:MAX_CHARS-self.length]
        text="".join(c if c in "\n\t" or not unicodedata.category(c).startswith("C") else " " for c in text)
        self.spans.append(Span(text,info.get("role","normal"),info.get("bold",False),info.get("italic",False),info.get("color",""),info.get("link",""),info.get("image","")))
        self.length+=len(text)
    def newline(self,n=1):
        self.pending_space=False
        if self.spans:
            end=self.spans[-1].text
            if not end.endswith("\n"*n):self.emit("\n"*n,link="",image="",role="normal")
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        # HTML permits an omitted </head> before body content. Never cross a
        # nested skipped element when correcting such markup.
        if tag=="body" or tag in BLOCK:
            for i,(name,_) in enumerate(self.stack):
                if name=="head" and not any(f.get("hidden") for _,f in self.stack[i+1:]):
                    del self.stack[i:];break
        if tag=="meta" and (a.get("name") or "").lower() in {"robots","pensai-navigator"}:
            if len(self.restrictions)<30:self.restrictions.append(clean(a.get("content") or ""))
        f=flags(a.get("style",""))
        f["hidden"]=f.get("hidden",False) or tag in SKIP or "hidden" in a or (a.get("aria-hidden") or "").lower()=="true"
        invisible=self.hidden() or f["hidden"]
        if not invisible:
            if tag in BLOCK:self.newline(1 if tag in {"br","li","tr","div"} else 2)
            if tag in {"h1","h2","h3","h4","h5","h6"}:f["role"]=tag;f["bold"]=True
            if tag in {"strong","b"}:f["bold"]=True
            if tag in {"em","i"}:f["italic"]=True
            if tag in {"code","pre","kbd","samp"}:f["role"]="code"
            if tag=="blockquote":f["role"]="quote"
            if tag=="a":f["link"]=safe_link(self.base,a.get("href"))
            if tag=="li":self.emit("•  ",role="normal")
            if tag in {"td","th"}:self.emit("   │  ",role="normal")
            if tag=="hr":self.emit("──────────────────────────",role="rule");self.newline(2)
            if tag=="img":
                alt=clean(a.get("alt") or "Immagine",150) or "Immagine"
                src=safe_link(self.base,a.get("src"));same=src and urlsplit(src).hostname==urlsplit(self.base).hostname and not re.search(r"\.(?:svg|jpe?g|gif|webp|ico|avif|bmp)$",urlsplit(src).path,re.I)
                if same and self.images<30:
                    self.images+=1;self.emit("  [Carica immagine: "+alt+"]  ",image=src,link="",role="image")
                else:self.emit("  ["+alt+" · immagine non caricata]  ",link="",role="muted")
        if tag not in VOID:
            if len(self.stack)>=128:raise NavError("HTML_TROPPO_COMPLESSO")
            self.stack.append((tag,f))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        was_hidden=self.hidden()
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                # A malformed close cannot expose contents of a skipped ancestor.
                if not any(f.get("hidden") for _,f in self.stack[i+1:]):del self.stack[i:]
                break
        if not was_hidden and tag in BLOCK:self.newline(1 if tag in {"li","tr","div"} else 2)
    def handle_data(self,data):
        if any(t=="title" for t,_ in self.stack):
            if sum(map(len,self.title))<1000:self.title.append(data[:1000])
            return
        if self.hidden():return
        if any(t=="pre" for t,_ in self.stack):self.emit(data);return
        # HTML whitespace collapsing across inline tags.
        val=re.sub(r"\s+"," ",data)
        if not val.strip():
            if self.spans and not self.spans[-1].text.endswith("\n"):self.pending_space=True
            return
        left=val.startswith(" ") or self.pending_space
        val=val.strip(" ")
        if left and self.spans and not self.spans[-1].text.endswith(("\n"," ")):val=" "+val
        self.pending_space=data[-1:].isspace();self.emit(val)

def parse_html(raw,base):
    parser=Renderer(base);parser.feed(raw);parser.close()
    return clean(" ".join(parser.title)) or urlsplit(base).hostname,parser.spans,parser.restrictions

def open_page(url,get=bounded):
    initial,final,chain,headers,body=request(url,get=get)
    ct=headers.get("content-type","");media=ct.split(";",1)[0].strip()
    raw=decode(body,ct);restrict=[]
    if headers.get("x-robots-tag"):restrict.append(clean(headers["x-robots-tag"]))
    if media in {"text/html","application/xhtml+xml"}:
        title,spans,r=parse_html(raw,final);restrict+=r
    elif media=="text/plain":
        title=urlsplit(final).hostname
        spans=[Span("".join(c if c in "\n\t" or not unicodedata.category(c).startswith("C") else " " for c in raw[:MAX_CHARS]))]
    else:raise NavError("FORMATO_NON_LEGGIBILE")
    return Page(title,final,spans,hashlib.sha256(body).hexdigest(),len(body),dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),restrict,chain)

def results_page(query,provider,results):
    spans=[Span("Risultati di ricerca\n","h1",True),Span(provider+" · "+str(len(results))+" risultati\n\n","muted"),Span(clean(query,200)+"\n\n","h2",True)]
    for item in results:
        u=item["url"];spans.extend([Span(item["title"]+"\n","h3",True,link=u),Span(u+"\n","muted",link=u),Span(item.get("source","")+"\n\n","muted")])
    if not results:spans.append(Span("Nessun risultato. Non significa che l'informazione non esista."))
    return Page("Ricerca · "+clean(query,45),"",spans,kind="search")
def home_page():
    return Page("Nuova scheda","",[Span("PENSAI\n","h1",True,color="#166a70"),Span("Il web, con consapevolezza.\n\n","h2",True),
        Span("Scrivi un indirizzo HTTPS oppure una ricerca nella barra superiore.\n\n"),
        Span("Esplora fonti pubbliche\n","h3",True),
        Span("Wikipedia italiana\n","h3",link="https://it.wikipedia.org/"),
        Span("Wikipedia inglese\n","h3",link="https://en.wikipedia.org/"),
        Span("W3C · standard del web\n","h3",link="https://www.w3.org/"),
        Span("Example Domain · pagina di prova\n\n","h3",link="https://example.org/"),
        Span("Modalità documentale: nessun JavaScript, cookie, login o risorsa esterna automatica.","muted")],kind="home")
