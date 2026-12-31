"""Small, bounded HTML-to-native-styled-text engine; never executes page code."""
from dataclasses import dataclass,field,replace
from html.parser import HTMLParser
import re,hashlib,datetime as dt,unicodedata
from urllib.parse import urljoin,urlsplit
from engine import NavError,address,decode as decode_text,clean
from resources import fetch,bounded_get,RASTER,MEDIA
from decoders import decode as decode_document
from styles import declarations,cascade,parse_css,discover
from policy import document_policy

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
    size:int=0
    align:str=""
    underline:bool=False
    form:int=-1
    background:str=""
    indent:int=0
    line_gap:int=0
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
    media_type:str=""
    raw_html:str=""
    style_urls:list=field(default_factory=list)
    forms:list=field(default_factory=list)
    resource_hashes:list=field(default_factory=list)
    csp:str=""
    session_mode:bool=False
    js_ids:list=field(default_factory=list)
    js_failures:int=0
    js_scripts:list=field(default_factory=list)
    js_hashes:list=field(default_factory=list)
    js_omitted:int=0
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

def flags(style):return declarations(style)

class Renderer(HTMLParser):
    def __init__(self,base,rules=(),forms=(),blocked=False):
        super().__init__(convert_charrefs=True)
        self.base=base;self.blocked=blocked;self.stack=[];self.frames=[];self.rules=rules;self.forms=forms;self.form_index=0;self.nodes=0;self.spans=[];self.title=[];self.length=0;self.restrictions=[];self.pending_space=False;self.images=0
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
        self.spans.append(Span(text,info.get("role","normal"),info.get("bold",False),info.get("italic",False),info.get("color",""),info.get("link",""),info.get("image",""),info.get("size",0),info.get("align",""),info.get("underline",False),info.get("form",-1),info.get("background",""),info.get("indent",0),info.get("line_gap",0)))
        self.length+=len(text)
    def newline(self,n=1):
        self.pending_space=False
        if self.spans:
            end=self.spans[-1].text
            if not end.endswith("\n"*n):self.emit("\n"*n,link="",image="",role="normal")
    def handle_starttag(self,tag,attrs):
        a=dict(attrs);self.nodes+=1
        if self.nodes>18000:raise NavError("HTML_TROPPO_COMPLESSO")
        # HTML permits an omitted </head> before body content. Never cross a
        # nested skipped element when correcting such markup.
        if tag=="body" or tag in BLOCK:
            for i,(name,_) in enumerate(self.stack):
                if name=="head" and not any(f.get("hidden") for _,f in self.stack[i+1:]):
                    del self.stack[i:];del self.frames[i:];break
        if tag=="meta" and (a.get("name") or "").lower() in {"robots","pensai-navigator"}:
            if len(self.restrictions)<30:self.restrictions.append(clean(a.get("content") or ""))
        f=cascade(self.rules,self.frames+[(tag,a)],"" if self.blocked else a.get("style",""))
        if tag=="form":
            idx=self.form_index;self.form_index+=1
            if not self.hidden() and not f.get("hidden") and "hidden" not in a and (a.get("aria-hidden") or "").lower()!="true" and idx<len(self.forms):
                form=self.forms[idx]
                self.newline(2)
                if form.valid and form.fields:self.emit("[Apri modulo di ricerca GET]",role="form",form=idx,link="",image="")
                else:self.emit("[Modulo non supportato]",role="muted",link="",image="")
                self.newline(2)
        f["hidden"]=f.get("hidden",False) or tag in SKIP or "hidden" in a or (a.get("aria-hidden") or "").lower()=="true"
        invisible=self.hidden() or f["hidden"]
        if not invisible:
            if tag in BLOCK:self.newline(1 if tag in {"br","li","tr","div"} else 2)
            if tag in {"h1","h2","h3","h4","h5","h6"}:f["role"]=tag;f.setdefault("bold",True)
            if tag in {"strong","b"}:f.setdefault("bold",True)
            if tag in {"em","i"}:f.setdefault("italic",True)
            if tag in {"code","pre","kbd","samp"}:f["role"]="code"
            if tag=="blockquote":f["role"]="quote"
            if tag=="a":f["link"]=safe_link(self.base,a.get("href"))
            if tag=="li":self.emit("•  ",role="normal")
            if tag in {"td","th"}:self.emit("   │  ",role="normal")
            if tag=="hr":self.emit("──────────────────────────",role="rule");self.newline(2)
            if tag=="img":
                alt=clean(a.get("alt") or "Immagine",150) or "Immagine"
                src=safe_link(self.base,a.get("src"));same=src and urlsplit(src).hostname==urlsplit(self.base).hostname and not re.search(r"\.(?:svg|ico|avif)$",urlsplit(src).path,re.I)
                if same and not self.blocked and self.images<30:
                    self.images+=1;self.emit("  [Carica immagine: "+alt+"]  ",image=src,link="",role="image")
                else:self.emit("  ["+alt+" · immagine non caricata]  ",link="",role="muted")
        if tag not in VOID:
            if len(self.stack)>=128:raise NavError("HTML_TROPPO_COMPLESSO")
            self.stack.append((tag,f));self.frames.append((tag,a))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        was_hidden=self.hidden()
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag:
                # A malformed close cannot expose contents of a skipped ancestor.
                if not any(f.get("hidden") for _,f in self.stack[i+1:]):del self.stack[i:];del self.frames[i:]
                break
        if not was_hidden and tag in BLOCK:self.newline(1 if tag in {"li","tr","div"} else 2)
    def handle_data(self,data):
        if any(t=="title" for t,_ in self.stack):
            if sum(map(len,self.title))<1000:self.title.append(data[:1000])
            return
        if self.hidden():return
        if any(t=="pre" for t,_ in self.stack) or self.state().get("pre"):self.emit(data);return
        # HTML whitespace collapsing across inline tags.
        val=re.sub(r"\s+"," ",data)
        if not val.strip():
            if self.spans and not self.spans[-1].text.endswith("\n"):self.pending_space=True
            return
        left=val.startswith(" ") or self.pending_space
        val=val.strip(" ")
        if left and self.spans and not self.spans[-1].text.endswith(("\n"," ")):val=" "+val
        self.pending_space=data[-1:].isspace();self.emit(val)

def prepare_html(raw,base,extra_css="",header=""):
    # Cap in-memory HTML; oversized content is refused, not silently discarded.
    if len(raw)>1_500_000:raise NavError("HTML_TROPPO_GRANDE_PER_RENDERER")
    css,sheets,forms=discover(raw,base)
    blocked=document_policy(raw,header)
    if blocked:css="";sheets=[];forms=[];extra_css=""
    parser=Renderer(base,parse_css(extra_css+"\n"+css),forms,blocked=bool(blocked))
    parser.feed(raw);parser.close()
    return clean(" ".join(parser.title)) or urlsplit(base).hostname,parser.spans,parser.restrictions,sheets,forms

def parse_html(raw,base,extra_css=""):
    title,spans,restrictions,_,_=prepare_html(raw,base,extra_css)
    return title,spans,restrictions

def open_page(url,get=bounded_get):
    return page_from_resource(fetch(url,"page",get=get))

def page_from_resource(res,session_mode=False):
    media=res.media
    restrict=[clean(res.robots)] if res.robots else []
    title=urlsplit(res.url).hostname;spans=[];raw="";sheets=[];forms=[];kind="web";policy=""
    if media in {"text/html","application/xhtml+xml"}:
        raw=decode_text(res.body,res.content_type)
        from parserbox import parse as isolated_parse
        title,spans,more,sheets,forms,policy=isolated_parse(raw,res.url,header=res.csp);restrict+=more
        if policy:restrict.append(policy)
    elif media=="text/plain":
        raw=decode_text(res.body,res.content_type)
        spans=[Span("".join(c if c in "\n\t" or not unicodedata.category(c).startswith("C") else " " for c in raw[:MAX_CHARS]))]
        raw=""
    elif media=="application/pdf":
        kind="pdf";title="PDF · "+urlsplit(res.url).path.rsplit("/",1)[-1]
        text=decode_document(res.body,"pdftext")
        spans=[Span("Documento PDF\n","h1",True),Span("[Visualizza una pagina del PDF]\n\n",role="image",image=res.url),
               Span("Testo estratto dalle prime 30 pagine; nessuna azione PDF eseguita.\n\n","muted"),Span("".join(c if c in "\n\t" or not unicodedata.category(c).startswith("C") else " " for c in text[:MAX_CHARS]) or "Nessun testo estraibile; usa la visualizzazione di pagina.")]
    elif media in RASTER:
        kind="image";title="Immagine · "+urlsplit(res.url).path.rsplit("/",1)[-1]
        spans=[Span(title+"\n","h1",True),Span("[Visualizza immagine]",role="image",image=res.url)]
    elif media in MEDIA:
        kind="media";title="Media · "+urlsplit(res.url).path.rsplit("/",1)[-1]
        spans=[Span(title+"\n","h1",True),Span("Usa Riproduci per aprire il contenuto in un player locale separato. Nessuno streaming automatico.\n\n"),Span(media,"muted")]
    else:raise NavError("FORMATO_NON_LEGGIBILE")
    return Page(title,res.url,spans,res.digest,len(res.body),dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),restrict,res.redirects,kind,media,raw,sheets,forms,csp=res.csp or policy,session_mode=session_mode)

def with_external_styles(page,get=bounded_get):
    if page.csp:raise NavError("POLICY_RISORSE_BLOCCATE")
    from parserbox import parse as isolated_parse
    _,_,_,verified_sheets,_,policy=isolated_parse(page.raw_html,page.url)
    if policy or list(page.style_urls)!=verified_sheets:raise NavError("POLICY_RISORSE_BLOCCATE")
    if not page.raw_html or not page.style_urls:raise NavError("NESSUN_FOGLIO_STILE")
    sheets=[];hashes=[];total=0
    for url in page.style_urls[:4]:
        res=fetch(url,"css",page.url,get);total+=len(res.body)
        if total>512*1024:raise NavError("FOGLI_STILE_TROPPO_GRANDI")
        sheets.append(decode_text(res.body,res.content_type));hashes.append({"url":res.url,"sha256":res.digest,"bytes":len(res.body)})
    title,spans,_,_,forms,_=isolated_parse(page.raw_html,page.url,"\n".join(sheets))
    return replace(page,title=title,spans=spans,forms=forms,resource_hashes=hashes)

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
        Span("Modalità documentale: CSS limitato, PDF, immagini, media locali. Nessun JavaScript, cookie, login o risorsa esterna automatica.","muted")],kind="home")
