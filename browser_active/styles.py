"""Constrained CSS cascade and document discovery. No URL execution or imports."""
import re
from functools import lru_cache
from dataclasses import dataclass,field
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit,urlunsplit,urlencode
from engine import address,NavError,clean

COLORS={"black":"#202b38","navy":"#193e66","blue":"#2457a5","green":"#137454","red":"#9d2538","purple":"#6943a0","teal":"#166a70","gray":"#576574","grey":"#576574","maroon":"#803044"}
IDENT=r"[A-Za-z_][A-Za-z0-9_-]{0,80}"
SIMPLE=re.compile(r"^(?:(?:[A-Za-z][A-Za-z0-9-]*|\*)?)(?:(?:[.#]"+IDENT+r")|(?:\[[A-Za-z][A-Za-z0-9_-]*(?:=[A-Za-z0-9_-]+)?\]))*$")
MAX_RULES=256
MAX_CSS=256000

def declarations(raw,only_important=None):
    out={};priority={}
    if not isinstance(raw,str):return out
    for part in raw[:4096].split(";"):
        key,sep,val=part.partition(":")
        if not sep:continue
        key=key.strip().lower();val=val.strip().lower()
        match=re.search(r"\s*!\s*important\s*$",val)
        imp=bool(match)
        if match:val=val[:match.start()].strip()
        if only_important is not None and imp!=only_important:continue
        if key in priority and priority[key] and not imp:continue
        priority[key]=imp
        if re.fullmatch(r"#[0-9a-f]{3}",val):val="#"+ "".join(c*2 for c in val[1:])
        if "url(" in val or "expression(" in val or "!" in val or "\\" in val:continue
        if key=="display" and val=="none" or key=="visibility" and val=="hidden":out["hidden"]=True
        if key=="font-weight":
            if val in {"bold","600","700","800","900"}:out["bold"]=True
            elif val in {"normal","400"}:out["bold"]=False
        if key=="font-style" and val in {"normal","italic","oblique"}:out["italic"]=val!="normal"
        if key=="font-size":
            m=re.fullmatch(r"(\d{1,2})(px|pt)",val)
            if m:
                size=int(m[1]) if m[2]=="pt" else round(int(m[1])*0.75)
                out["size"]=max(10,min(30,size))
            else:
                m=re.fullmatch(r"(\d(?:\.\d{1,2})?)(em|rem)",val)
                if m:out["size"]=max(10,min(30,round(float(m[1])*12)))
        if key=="text-align" and val in {"left","center","right"}:out["align"]=val
        if key in {"background","background-color"} and re.fullmatch(r"#[0-9a-f]{6}",val):
            r,g,b=(int(val[i:i+2],16) for i in (1,3,5))
            if (r*299+g*587+b*114)/1000>210:out["background"]=val
        if key in {"margin-left","padding-left"}:
            m=re.fullmatch(r"(\d{1,3})px",val)
            if m:out["indent"]=min(100,int(m[1]))
        if key=="line-height":
            m=re.fullmatch(r"(\d{1,2})px",val)
            if m:out["line_gap"]=max(0,min(15,int(m[1])-14))
        if key=="text-decoration" and val in {"underline","none"}:out["underline"]=val=="underline"
        if key=="white-space" and val=="pre":out["pre"]=True
        if key=="color":
            if val in COLORS:out["color"]=COLORS[val]
            elif re.fullmatch(r"#[0-9a-f]{6}",val):
                r,g,b=(int(val[i:i+2],16) for i in (1,3,5))
                if (r*299+g*587+b*114)/1000<135:out["color"]=val
    return out

def selector(raw):
    raw=raw.strip()
    raw=re.sub(r"""\[([A-Za-z][A-Za-z0-9_-]*)=(["'])([A-Za-z0-9_-]+)\2\]""",r"[\1=\3]",raw)
    if not raw or len(raw)>250 or any(x in raw for x in (":","+","~","\\","@")):return None
    parts=re.split(r"\s*(>)\s*|\s+",raw);parts=[p for p in parts if p]
    tokens=[];rels=[];next_rel=" "
    for p in parts:
        if p==">":
            if not tokens or next_rel==">":return None
            next_rel=">";continue
        if not SIMPLE.fullmatch(p) or p=="" or len(tokens)>=4:return None
        if tokens:rels.append(next_rel)
        tokens.append(p);next_rel=" "
    if next_rel==">" or not tokens:return None
    spec=(sum(t.count("#") for t in tokens),sum(t.count(".")+t.count("[") for t in tokens),sum(t[0] not in "#.*" for t in tokens))
    return tokens,rels,spec

def matches_simple(token,frame):
    tag,attrs=frame
    m=re.match(r"^(?:[A-Za-z][A-Za-z0-9-]*|\*)",token)
    if m and m[0]!="*" and tag!=m[0].lower():return False
    classes=set((attrs.get("class") or "").split())
    for mark,name in re.findall(r"([.#])("+IDENT+r")",token):
        if mark=="#" and attrs.get("id")!=name:return False
        if mark=="." and name not in classes:return False
    for attr,val in re.findall(r"\[([A-Za-z][A-Za-z0-9_-]*)(?:=([A-Za-z0-9_-]+))?\]",token):
        if attr not in attrs or val and attrs.get(attr)!=val:return False
    return True

def matches(sel,frames):
    tokens,rels,_=sel
    if not frames or not matches_simple(tokens[-1],frames[-1]):return False
    @lru_cache(maxsize=128)
    def step(i,pos):
        if i<0:return True
        if rels[i]==">":
            return pos>=0 and matches_simple(tokens[i],frames[pos]) and step(i-1,pos-1)
        for j in range(pos,-1,-1):
            if matches_simple(tokens[i],frames[j]) and step(i-1,j-1):return True
        return False
    # Limit ancestry search (4 selector components and at most 32 ancestors).
    return step(len(tokens)-2,len(frames)-2)

@dataclass(frozen=True)
class Rule:
    sel:tuple
    values:dict
    order:int
    important:dict=field(default_factory=dict)

def parse_css(css):
    if not isinstance(css,str):return []
    raw=re.sub(r"/\*.*?\*/","",css[:MAX_CSS],flags=re.S);out=[];pos=0
    while pos<len(raw) and len(out)<MAX_RULES:
        left=raw.find("{",pos)
        if left<0:break
        prefix=raw[pos:left].strip()
        # @import and other semicolon-ended rules are never loaded.
        if ";" in prefix:prefix=prefix.rsplit(";",1)[1].strip()
        depth=1;right=left+1
        while right<len(raw) and depth:
            if raw[right]=="{":depth+=1
            if raw[right]=="}":depth-=1
            right+=1
        if depth:break
        block=raw[left+1:right-1];pos=right
        if prefix.startswith("@") or "{" in block or "}" in block:continue
        values=declarations(block,False);important=declarations(block,True)
        if not values and not important:continue
        for item in prefix.split(",")[:16]:
            sel=selector(item)
            if sel and len(out)<MAX_RULES:out.append(Rule(sel,values,len(out),important))
    return out

def cascade(rules,frames,inline):
    out={}
    # Match only simple/short selectors against a bounded ancestry.
    matched=sorted((r for r in rules if matches(r.sel,frames[-32:])),key=lambda r:(r.sel[2],r.order))
    for rule in matched:out.update(rule.values)
    out.update(declarations(inline,False))
    for rule in matched:out.update(rule.important)
    out.update(declarations(inline,True))
    return out

def same_url(base,href):
    try:
        u=urljoin(base,href)
        if urlsplit(u).scheme.lower()!="https":return ""
        u=address(u)
        return u if urlsplit(u).hostname==urlsplit(base).hostname else ""
    except (NavError,ValueError,TypeError):return ""

@dataclass
class Form:
    action:str
    fields:list
    valid:bool=True

class Discover(HTMLParser):
    def __init__(self,base):
        super().__init__(convert_charrefs=True)
        self.base=base;self.css=[];self.sheets=[];self.forms=[];self.form=None;self.instyle=False;self.style_chars=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="style":self.instyle=True
        if tag=="link" and "stylesheet" in (a.get("rel") or "").lower().split():
            u=same_url(self.base,a.get("href"))
            if u and len(self.sheets)<4 and u not in self.sheets:self.sheets.append(u)
        if tag=="form":
            if self.form is not None:self.form.valid=False
            action=same_url(self.base,a.get("action") or self.base)
            self.form=Form(action,[],bool(action) and (a.get("method") or "get").lower()=="get")
            if len(self.forms)<32:self.forms.append(self.form)
        if self.form is not None and tag in {"input","select","textarea"}:
            if tag!="input":self.form.valid=False;return
            typ=(a.get("type") or "text").lower();name=a.get("name") or ""
            if "disabled" in a or typ in {"submit","button","reset"}:return
            if typ not in {"search","text","number"} or not re.fullmatch(IDENT,name) or re.search(r"pass|secret|token|auth|login|email|credit|card|pin|key",name,re.I):
                self.form.valid=False;return
            if len(self.form.fields)>=8 or any(n==name for n,_ in self.form.fields):self.form.valid=False;return
            self.form.fields.append((name,clean(a.get("placeholder") or name,100)))
    def handle_endtag(self,tag):
        if tag=="style":self.instyle=False
        if tag=="form":self.form=None
    def handle_data(self,data):
        if self.instyle and self.style_chars<MAX_CSS:
            d=data[:MAX_CSS-self.style_chars];self.css.append(d);self.style_chars+=len(d)

def discover(raw,base):
    d=Discover(base);d.feed(raw);d.close()
    return "".join(d.css),d.sheets,d.forms

def form_url(form,values):
    if not form.valid or not form.fields or set(values)!={n for n,_ in form.fields}:raise NavError("MODULO_NON_VALIDO")
    for value in values.values():
        if not isinstance(value,str) or len(value)>200 or any(ord(c)<32 or ord(c)==127 for c in value):raise NavError("VALORE_NON_VALIDO")
    p=urlsplit(form.action);return address(urlunsplit(("https",p.netloc,p.path,urlencode(values),"")))
