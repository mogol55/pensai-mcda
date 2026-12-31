"""Small DOM compatibility layer for explicitly approved inline scripts."""
import json,re,hashlib,base64,hmac
from urllib.parse import urljoin,urlsplit
from resources import fetch,bounded_get
from engine import address
from policy import document_policy
from html.parser import HTMLParser
from dataclasses import dataclass
from engine import NavError,clean
from jsbox import run
MAX_NODES=500
MAX_TEXT=100000
MAX_SCRIPTS=12
TAGS={"html","body","main","section","article","header","footer","nav","aside","div","p","span","h1","h2","h3","h4","h5","h6",
      "ul","ol","li","table","thead","tbody","tr","td","th","strong","b","em","i","code","pre","blockquote","button","a","label","br","hr"}
VOID={"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr","frame"}
SKIP={"head","title","style","iframe","frame","object","embed","svg","math","template","noscript","form","textarea","select","video","audio","canvas"}
NAME=re.compile(r"^[A-Za-z_][A-Za-z0-9_.:-]{0,80}$")
CLASS=re.compile(r"^[A-Za-z0-9_ -]{0,300}$")

@dataclass
class Material:
    nodes:list
    scripts:list
    omitted:int
    csp:bool

class Collect(HTMLParser):
    def __init__(self,base="",external=False):
        super().__init__(convert_charrefs=True)
        self.base=base;self.external=external
        self.nodes=[{"tag":"body","attrs":{},"parent":-1,"text":""}]
        self.stack=[];self.scripts=[];self.script=None;self.omitted=0;self.csp=False;self.text=0
    def hidden(self):return any(f[2] for f in self.stack)
    def parent(self):
        for _,i,_ in reversed(self.stack):
            if i>=0:return i
        return 0
    def add(self,tag,attrs,text=""):
        if len(self.nodes)>=MAX_NODES:raise NavError("DOM_LIMITE_NODI")
        self.nodes.append({"tag":tag,"attrs":attrs,"parent":self.parent(),"text":text})
        return len(self.nodes)-1
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta" and (a.get("http-equiv") or "").lower()=="content-security-policy":self.csp=True
        if tag=="script":
            # Scripts in a normal head or body are eligible. No external
            # scripts, modules, inline event handler attributes or templates.
            hidden=any(f[2] and f[0]!="head" for f in self.stack)
            typ=(a.get("type") or "").lower().strip()
            eligible=not hidden and "src" not in a and typ in ("","text/javascript","application/javascript") and len(self.scripts)<MAX_SCRIPTS
            self.script=[] if eligible else None
            if not eligible:
                if self.external and self.base and not hidden and len(self.scripts)<MAX_SCRIPTS and typ in ("","text/javascript","application/javascript") and "src" in a and not any(k in a for k in ("async","defer","nomodule")):
                    try:
                        url=address(urljoin(self.base,a.get("src") or ""))
                        integrity=a.get("integrity") or ""
                        m=re.fullmatch(r"(sha256|sha384|sha512)-([A-Za-z0-9+/]+={0,2})",integrity)
                        if not a.get("src") or not m or urlsplit(url).hostname!=urlsplit(self.base).hostname or a.get("crossorigin","anonymous") not in ("","anonymous"):raise ValueError()
                        digest=base64.b64decode(m[2],validate=True)
                        if len(digest)!=hashlib.new(m[1]).digest_size:raise ValueError()
                        self.scripts.append({"url":url,"algorithm":m[1],"digest":m[2]})
                    except (ValueError,TypeError):self.omitted+=1
                else:self.omitted+=1
        skip=tag in SKIP or tag=="script" or "hidden" in a
        # The source parser resolves the common omitted head end tag.
        if tag=="body":
            for j,(n,_,_) in enumerate(self.stack):
                if n=="head" and not any(f[2] for f in self.stack[j+1:]):
                    del self.stack[j:];break
        index=-1
        if not (skip or self.hidden()) and tag in TAGS and tag not in {"html","body"}:
            fields={}
            if isinstance(a.get("id"),str) and NAME.fullmatch(a["id"]):fields["id"]=a["id"]
            if isinstance(a.get("class"),str) and CLASS.fullmatch(a["class"]):fields["class"]=a["class"]
            if isinstance(a.get("title"),str):fields["title"]=clean(a["title"],160)
            index=self.add(tag,fields)
        if tag not in VOID:
            if len(self.stack)>=100:raise NavError("DOM_NESTING_LIMIT")
            self.stack.append((tag,index,skip))
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:self.handle_endtag(tag)
    def handle_endtag(self,tag):
        if tag=="script":
            if self.script is not None:
                code="".join(self.script)
                if len(code.encode("utf-8"))<=24*1024 and code.strip():self.scripts.append(code)
                else:self.omitted+=1
            self.script=None
        for j in range(len(self.stack)-1,-1,-1):
            if self.stack[j][0]==tag:
                if not any(f[2] for f in self.stack[j+1:]):del self.stack[j:]
                break
    def handle_data(self,data):
        if self.script is not None and any(t=="script" for t,_,_ in self.stack):
            if sum(map(len,self.script))<=24*1024:self.script.append(data[:24*1024+1])
            return
        if self.hidden():return
        if self.text+len(data)>MAX_TEXT:raise NavError("DOM_LIMITE_TESTO")
        self.text+=len(data)
        if data.strip():self.add("#text",{},data)

def collect(raw,base="",external=False):
    if not isinstance(raw,str) or len(raw)>1_500_000:raise NavError("DOM_HTML_TROPPO_GRANDE")
    p=Collect(base,external);p.feed(raw);p.close()
    return Material(p.nodes,p.scripts,p.omitted,p.csp or bool(document_policy(raw)))

def hydrate(material,base,get=bounded_get):
    """External code requires explicit opt-in, exact same host and byte SRI."""
    if material.csp:raise NavError("CSP_BLOCCA_LAB_JS")
    codes=[];hashes=[];total=0
    for item in material.scripts:
        if isinstance(item,str):codes.append(item);continue
        r=fetch(item["url"],"script",base,get)
        expected=base64.b64decode(item["digest"],validate=True)
        if not hmac.compare_digest(hashlib.new(item["algorithm"],r.body).digest(),expected):raise NavError("SCRIPT_INTEGRITA_NON_VALIDA")
        try:code=r.body.decode("utf-8-sig","strict")
        except UnicodeError as e:raise NavError("SCRIPT_UTF8_RICHIESTO") from e
        codes.append(code);hashes.append({"url":r.url,"sha256":r.digest})
    if sum(len(s.encode("utf-8")) for s in codes)>MAX_SCRIPTS*24*1024:raise NavError("SCRIPT_LIMITE")
    return Material(material.nodes,codes,material.omitted,False),hashes

# No host functions are exposed. JS can only modify a bounded in-memory DOM.
# Serialization occurs in the same untrusted interpreter; Python validates
# every result and never interprets returned HTML/URLs or code.
BOOTSTRAP=r"""
(function(input,scripts,click){
  var all=[], max=500, callbacks=[], failures=0, events=0;
  var join=Array.prototype.join, stringify=JSON.stringify, callEval=(0,eval);
  function Node(tag,attrs,text){
    if(all.length>=max)throw new Error('NODE_LIMIT');
    this.tagName=tag.toUpperCase(); this._tag=tag;
    this._attrs=attrs||{}; this._text=String(text||'');
    this.childNodes=[]; this.parentNode=null; this._events={}; all.push(this);
  }
  Node.prototype.appendChild=function(n){
    if(!(n instanceof Node)||n===this)throw new Error('NODE');
    for(var p=this;p;p=p.parentNode)if(p===n)throw new Error('CYCLE');
    if(n.parentNode)n.parentNode.removeChild(n);
    n.parentNode=this;this.childNodes.push(n);return n;
  };
  Node.prototype.removeChild=function(n){var i=this.childNodes.indexOf(n);if(i<0)throw new Error('CHILD');this.childNodes.splice(i,1);n.parentNode=null;return n;};
  Node.prototype.getAttribute=function(name){name=String(name);return Object.prototype.hasOwnProperty.call(this._attrs,name)?this._attrs[name]:null;};
  Node.prototype.setAttribute=function(name,v){name=String(name);if(!/^(id|class|title|data-[a-zA-Z0-9_-]+)$/.test(name))throw new Error('ATTR');this._attrs[name]=String(v).slice(0,300);};
  Node.prototype.removeAttribute=function(name){delete this._attrs[String(name)];};
  Object.defineProperty(Node.prototype,'id',{get:function(){return this.getAttribute('id')||'';},set:function(v){this.setAttribute('id',v);}});
  Object.defineProperty(Node.prototype,'className',{get:function(){return this.getAttribute('class')||'';},set:function(v){this.setAttribute('class',v);}});
  Object.defineProperty(Node.prototype,'classList',{get:function(){
    var n=this;
    function values(){return n.className.split(/\s+/).filter(function(x){return x.length;});}
    function valid(t){t=String(t);if(!/^[A-Za-z0-9_-]{1,80}$/.test(t))throw new Error('CLASS');return t;}
    return {contains:function(t){return values().indexOf(valid(t))>=0;},
      add:function(t){t=valid(t);var v=values();if(v.indexOf(t)<0)v.push(t);n.className=v.join(' ');},
      remove:function(t){t=valid(t);n.className=values().filter(function(x){return x!==t;}).join(' ');},
      toggle:function(t,force){t=valid(t);var has=this.contains(t);var want=arguments.length>1?!!force:!has;if(want)this.add(t);else this.remove(t);return want;}};
  }});
  Node.prototype.hasAttribute=function(k){return this.getAttribute(k)!==null;};
  Node.prototype.remove=function(){if(this.parentNode)this.parentNode.removeChild(this);};
  Object.defineProperty(Node.prototype,'firstChild',{get:function(){return this.childNodes[0]||null;}});
  Object.defineProperty(Node.prototype,'lastChild',{get:function(){return this.childNodes[this.childNodes.length-1]||null;}});
  Node.prototype.contains=function(node){for(var p=node;p;p=p.parentNode)if(p===this)return true;return false;};
  Object.defineProperty(Node.prototype,'children',{get:function(){return this.childNodes.filter(function(n){return n._tag!=='#text';});}});
  Object.defineProperty(Node.prototype,'textContent',{get:function(){if(this._tag==='#text')return this._text;return this.childNodes.map(function(n){return n.textContent;}).join('');},
    set:function(v){v=String(v).slice(0,25000);if(this._tag==='#text'){this._text=v;return;}while(this.childNodes.length)this.removeChild(this.childNodes[0]);this.appendChild(new Node('#text',{},v));}});
  Object.defineProperty(Node.prototype,'innerText',{get:function(){return this.textContent;},set:function(v){this.textContent=v;}});
  Node.prototype.addEventListener=function(type,fn){if(typeof fn!=='function'||!['click','DOMContentLoaded'].some(function(x){return x===type;}))return;var a=this._events[type]||(this._events[type]=[]);if(a.length<8)a.push(fn);};
  Node.prototype.dispatchEvent=function(ev){if(!ev||ev.type!=='click')return false;var a=this._events.click||[];for(var i=0;i<a.length;i++){a[i].call(this,{type:'click',target:this,preventDefault:function(){}});events++;}return true;};
  function matches(n,s){if(n._tag==='#text')return false;
    var parts=s.match(/^[A-Za-z_][A-Za-z0-9_-]*|^\*|[.#][A-Za-z_][A-Za-z0-9_-]*/g)||[];
    for(var i=0;i<parts.length;i++){var p=parts[i];if(p.charAt(0)==='#'){if(n.id!==p.slice(1))return false;}
      else if(p.charAt(0)==='.'){if(n.className.split(/\s+/).indexOf(p.slice(1))<0)return false;}
      else if(p!=='*'&&n._tag!==p.toLowerCase())return false;}return parts.length>0;
  }
  function walk(n,fn){for(var i=0;i<n.childNodes.length;i++){var c=n.childNodes[i];fn(c);walk(c,fn);}}
  function select(root,s){s=String(s);if(s.length>200||!(/^(?:[A-Za-z_][A-Za-z0-9_-]{0,80}|\*)?(?:[.#][A-Za-z_][A-Za-z0-9_-]{0,80})*$/.test(s))||!s)throw new Error('SELECTOR');var out=[];walk(root,function(n){if(matches(n,s))out.push(n);});return out;}
  Node.prototype.querySelectorAll=function(s){return select(this,s);};
  Node.prototype.querySelector=function(s){return select(this,s)[0]||null;};
  var map=[];
  for(var i=0;i<input.length;i++){var r=input[i],n=new Node(r.tag,r.attrs,r.text);map.push(n);if(r.parent>=0)map[r.parent].appendChild(n);}
  var doc={body:map[0],documentElement:map[0],readyState:'loading',
    getElementById:function(id){var v=null;walk(map[0],function(n){if(!v&&n.id===String(id))v=n;});return v;},
    querySelector:function(s){return select(map[0],s)[0]||null;},
    querySelectorAll:function(s){return select(map[0],s);},
    createElement:function(tag){tag=String(tag).toLowerCase();if(!/^(?:div|p|span|h[1-6]|ul|ol|li|strong|em|code|pre|button|section|article)$/.test(tag))throw new Error('TAG');return new Node(tag,{},'');},
    createTextNode:function(t){return new Node('#text',{},String(t).slice(0,25000));},
    addEventListener:function(type,fn){if(type==='DOMContentLoaded'&&typeof fn==='function'&&callbacks.length<20)callbacks.push(fn);}};
  var global=Function('return this')();
  global.document=doc;global.window=global;global.self=global;global.console={log:function(){},warn:function(){},error:function(){}};
  global.addEventListener=function(t,f){doc.addEventListener(t,f);};
  for(var i=0;i<scripts.length;i++){try{callEval(scripts[i]);}catch(e){failures++;}}
  doc.readyState='complete';
  for(var i=0;i<callbacks.length;i++){try{callbacks[i].call(doc,{type:'DOMContentLoaded'});}catch(e){failures++;}}
  if(click){try{var node=doc.getElementById(click);if(node)node.dispatchEvent({type:'click'});else failures++;}catch(e){failures++;}}
  var rows=[],ids=[];
  function dump(n,depth){
    if(rows.length>=500||depth>32)return;
    if(n._tag==='#text'){rows.push({tag:'#text',depth:depth,text:String(n._text).slice(0,25000),id:''});return;}
    rows.push({tag:n._tag,depth:depth,text:'',id:String(n.id||'').slice(0,81)});
    if(n.id&&n._events&&n._events.click&&n._events.click.length)ids.push(String(n.id).slice(0,81));
    for(var i=0;i<n.childNodes.length;i++)dump(n.childNodes[i],depth+1);
  }
  dump(map[0],0);
  return stringify({rows:rows,click_ids:ids,failures:failures,events:events});
})
"""

def evaluate(material,click="",runner=run):
    if material.csp:raise NavError("CSP_BLOCCA_LAB_JS")
    if not material.scripts:raise NavError("NESSUNO_SCRIPT_INLINE_SUPPORTATO")
    if any(not isinstance(s,str) for s in material.scripts):raise NavError("SCRIPT_ESTERNO_NON_VERIFICATO")
    if click and not NAME.fullmatch(click):raise NavError("EVENTO_NON_VALIDO")
    source=BOOTSTRAP+"("+",".join(json.dumps(x,ensure_ascii=True,separators=(",",":")) for x in (material.nodes,material.scripts,click))+")"
    try:data=json.loads(runner(source))
    except (ValueError,TypeError) as e:
        if isinstance(e,NavError):raise
        raise NavError("DOM_OUTPUT_NON_VALIDO") from e
    if type(data) is not dict or set(data)!={"rows","click_ids","failures","events"}:raise NavError("DOM_OUTPUT_NON_VALIDO")
    rows=data["rows"];ids=data["click_ids"]
    if type(rows) is not list or len(rows)>500 or type(ids) is not list or len(ids)>500:raise NavError("DOM_OUTPUT_NON_VALIDO")
    text_size=0
    for row in rows:
        if type(row) is not dict or set(row)!={"tag","depth","text","id"} or row["tag"] not in TAGS|{"#text"} or type(row["depth"]) is not int or not 0<=row["depth"]<=32 or not isinstance(row["text"],str) or not isinstance(row["id"],str):raise NavError("DOM_OUTPUT_NON_VALIDO")
        text_size+=len(row["text"])
        if text_size>MAX_TEXT or len(row["id"])>81:raise NavError("DOM_OUTPUT_TROPPO_GRANDE")
    if any(not isinstance(i,str) or not NAME.fullmatch(i) for i in ids) or any(type(data[k]) is not int or not 0<=data[k]<=10000 for k in ("failures","events")):raise NavError("DOM_OUTPUT_NON_VALIDO")
    return data
