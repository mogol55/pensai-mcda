"""PENSAI Browser 1.0 Beta 4 — isolated activity and session laboratory."""
import json,os,queue,stat,sys,tempfile,threading,subprocess,unicodedata,tkinter as tk
from dataclasses import replace as dataclass_replace
from tkinter import ttk,messagebox,simpledialog,filedialog
from pathlib import Path
from urllib.parse import urlsplit
from engine import address,search_web,NavError,clean
from render import open_page,home_page,results_page,with_external_styles,page_from_resource,Page,Span
from resources import fetch
from decoders import decode as decode_document,start_player
from styles import form_url
from domlab import evaluate as evaluate_dom,hydrate as hydrate_dom
from parserbox import collect_dom,login_forms
from sessions import Session,scope
import streaming

VERSION="1.0.0b4"
BG="#edf1f0";NAV="#183e43";ACCENT="#147b76";INK="#18313a";MUTED="#52686d";PAPER="#ffffff"
MAX_TABS=8
MAX_HISTORY=10

class TabState:
    def __init__(self):self.history=[home_page()];self.index=0
    @property
    def page(self):return self.history[self.index]
    def visit(self,page,replace=False):
        if replace:self.history[self.index]=page
        else:
            del self.history[self.index+1:];self.history.append(page)
            if len(self.history)>MAX_HISTORY:self.history.pop(0)
            self.index=len(self.history)-1
    def shift(self,d):
        dest=self.index+d
        if 0<=dest<len(self.history):self.index=dest;return True
        return False

class BookmarkStore:
    def __init__(self,directory):self.directory=directory;self.path=directory/"bookmarks.json"
    def prepare(self):
        self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        s=self.directory.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:raise OSError("Cartella dati non privata")
    def load(self):
        if not self.path.exists() and not self.path.is_symlink():return {}
        self.prepare()
        fd=os.open(self.path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as f:
            s=os.fstat(f.fileno())
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:raise OSError("Preferiti non privati")
            raw=f.read(256001)
        if len(raw)>256000:raise ValueError("Preferiti troppo grandi")
        data=json.loads(raw)
        if type(data) is not dict or len(data)>500:raise ValueError("Preferiti non validi")
        for u,t in data.items():
            if address(u)!=u or not isinstance(t,str) or len(t)>300:raise ValueError("Preferiti non validi")
        return data
    def save(self,data):
        self.prepare()
        if self.path.is_symlink():raise OSError("Link simbolico non ammesso")
        fd,tmp=tempfile.mkstemp(prefix=".bookmarks-",dir=self.directory)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)

def save_download(path,body):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb") as f:f.write(body);f.flush();os.fsync(f.fileno())
    except BaseException:
        path.unlink(missing_ok=True);raise

def classify(value):
    value=value.strip()
    if not value:raise NavError("INDIRIZZO_O_RICERCA_VUOTI")
    if "://" in value or (" " not in value and "." in value.split("/")[0]) or value.startswith(("file:","javascript:","data:","localhost","http:","https:")):
        return "url",address(value)
    return "search",value

class Tab:
    def __init__(self,notebook):
        self.frame=ttk.Frame(notebook);self.state=TabState();self.images=[];self.find_matches=[];self.find_pos=-1
        self.text=tk.Text(self.frame,wrap="word",background=PAPER,foreground=INK,relief="flat",padx=34,pady=25,
                          font=("DejaVu Sans",12),spacing1=2,spacing3=4,state="disabled",cursor="arrow",selectbackground="#c8e8e4")
        bar=ttk.Scrollbar(self.frame,command=self.text.yview);self.text.configure(yscrollcommand=bar.set)
        bar.pack(side="right",fill="y");self.text.pack(fill="both",expand=True)
        self.text.tag_configure("find",background="#f9de8d",foreground=INK)
        self.text.tag_configure("find_current",background="#f7ad56",foreground=INK)
        self.rendered_page=None;self.rev=0;self.zoom=100;self.session=None;self.pending_auth_url=""

def dom_page(page,click="",external=False):
    if page.session_mode or page.csp:raise NavError("JS_SESSIONE_O_CSP_BLOCCATA")
    mat=collect_dom(page.raw_html,page.url,external=external)
    hashes=[]
    if click and page.js_scripts:
        mat.scripts=page.js_scripts;mat.omitted=page.js_omitted;hashes=page.js_hashes
    elif external:mat,hashes=hydrate_dom(mat,page.url)
    result=evaluate_dom(mat,click)
    spans=[Span("Vista DOM isolata\n","h1",True),Span("ECMAScript Duktape · seccomp · script omessi: "+str(mat.omitted)+" · errori JS: "+str(result["failures"])+" · eventi: "+str(result["events"])+"\n\n","muted")]
    roles={}
    for item in result["rows"]:
        tag=item["tag"];depth=item["depth"]
        if tag!="#text":
            roles[depth]=tag
            if tag in {"p","div","section","li","button","h1","h2","h3","h4","h5","h6"}:spans.append(Span("\n"))
        else:
            role=roles.get(depth-1,"normal")
            role=role if role in {"h1","h2","h3","h4","h5","h6","code","pre"} else "normal"
            if role=="pre":role="code"
            text="".join(c if c in "\n\t" or not unicodedata.category(c).startswith("C") else " " for c in item["text"])
            spans.append(Span(text,role,role.startswith("h")))
    if result["click_ids"]:spans.append(Span("\n\nEventi disponibili: "+", ".join(result["click_ids"][:30]),"muted"))
    return dataclass_replace(page,title="DOM · "+page.title.removeprefix("DOM · "),spans=spans,kind="dom",style_urls=[],forms=[],resource_hashes=[],js_ids=result["click_ids"],js_failures=result["failures"],js_scripts=mat.scripts,js_hashes=hashes,js_omitted=mat.omitted)

class Browser:
    def __init__(self,root,store=None):
        self.root=root;self.store=store or BookmarkStore(Path.home()/".local/share/pensai-browser-1.0-beta4")
        self.tabs={};self.jobs=queue.Queue();self.busy=False;self.searx="";self.players=set();self.stream_players=set();self.player_results=queue.Queue()
        root.title("PENSAI Browser · 1.0 Beta 4");root.geometry("1280x820");root.minsize(870,580);root.configure(bg=BG)
        self.bookmarks_ok=True
        try:self.bookmarks=self.store.load()
        except (OSError,ValueError,TypeError):
            self.bookmarks={};self.bookmarks_ok=False;root.after(200,lambda:messagebox.showwarning("Preferiti","Archivio non leggibile. Nessuna modifica automatica.",parent=root))
        style=ttk.Style(root);style.theme_use("clam")
        style.configure(".",background=BG,foreground=INK,font=("DejaVu Sans",10))
        style.configure("TButton",padding=(10,7),background="#e0e9e7",borderwidth=0)
        style.map("TButton",background=[("active","#c8ddd9"),("disabled","#e9eeed")])
        style.configure("Accent.TButton",background=ACCENT,foreground=PAPER)
        style.map("Accent.TButton",background=[("active","#126b67")])
        style.configure("TNotebook",background=BG,borderwidth=0)
        style.configure("TNotebook.Tab",background="#dce8e5",foreground=INK,padding=(15,9),font=("DejaVu Sans",10))
        style.map("TNotebook.Tab",background=[("selected",PAPER)],foreground=[("selected",NAV)])
        header=tk.Frame(root,bg=NAV,padx=15,pady=8);header.pack(fill="x")
        tk.Label(header,text="PENSAI",font=("DejaVu Sans",14,"bold"),bg=NAV,fg="#ffffff").pack(side="left")
        tk.Label(header,text="  BROWSER",font=("DejaVu Sans",12),bg=NAV,fg="#b5e3dd").pack(side="left")
        tk.Label(header,text="1.0 BETA 4   ·   motore autonomo",font=("DejaVu Sans",9),bg=NAV,fg="#d7e8e5").pack(side="right")
        tabbar=ttk.Frame(root,padding=(8,4));tabbar.pack(fill="x")
        ttk.Label(tabbar,text="Schede",foreground=MUTED).pack(side="left",padx=4)
        ttk.Button(tabbar,text="+ Nuova",command=self.new_tab).pack(side="left",padx=4)
        ttk.Button(tabbar,text="Chiudi scheda",command=self.close_tab).pack(side="left")
        ttk.Button(tabbar,text="Stili CSS",command=self.load_styles).pack(side="left",padx=(8,2))
        ttk.Button(tabbar,text="Salva file",command=self.download).pack(side="left",padx=2)
        ttk.Button(tabbar,text="Riproduci",command=self.play_media).pack(side="left",padx=2)
        ttk.Button(tabbar,text="−",width=3,command=lambda:self.change_zoom(-10)).pack(side="left",padx=(8,1))
        self.zoom_label=tk.StringVar(value="100%")
        ttk.Label(tabbar,textvariable=self.zoom_label).pack(side="left")
        ttk.Button(tabbar,text="+",width=3,command=lambda:self.change_zoom(10)).pack(side="left",padx=1)
        ttk.Button(tabbar,text="Cronologia",command=self.show_history).pack(side="right")
        ttk.Button(tabbar,text="Preferiti",command=self.show_bookmarks).pack(side="right",padx=4)
        toolbar=ttk.Frame(root,padding=(8,5));toolbar.pack(fill="x")
        self.back=ttk.Button(toolbar,text="←",width=3,command=lambda:self.move(-1));self.back.pack(side="left",padx=2)
        self.forward=ttk.Button(toolbar,text="→",width=3,command=lambda:self.move(1));self.forward.pack(side="left",padx=2)
        self.reload=ttk.Button(toolbar,text="⟳",width=3,command=self.refresh);self.reload.pack(side="left",padx=2)
        ttk.Button(toolbar,text="Home",command=self.home).pack(side="left",padx=(2,7))
        self.url=tk.StringVar()
        self.entry=ttk.Entry(toolbar,textvariable=self.url,font=("DejaVu Sans",11));self.entry.pack(side="left",fill="x",expand=True,padx=(0,5))
        self.entry.bind("<Return>",lambda _:self.go())
        self.go_btn=ttk.Button(toolbar,text="Vai",style="Accent.TButton",command=self.go);self.go_btn.pack(side="left")
        self.provider=tk.StringVar(value="Wikipedia IT")
        self.provider_box=ttk.Combobox(toolbar,textvariable=self.provider,state="readonly",values=["Wikipedia IT","Wikipedia EN","Crossref","SearXNG"],width=14)
        self.provider_box.pack(side="left",padx=5);self.provider_box.bind("<<ComboboxSelected>>",lambda _:self.provider_changed())
        self.star=ttk.Button(toolbar,text="☆",width=3,command=self.toggle_bookmark);self.star.pack(side="left",padx=2)
        ttk.Button(toolbar,text="Fonte",command=self.source_info).pack(side="left",padx=2)
        ttk.Button(toolbar,text="Trova",command=self.toggle_find).pack(side="left",padx=2)
        labbar=ttk.Frame(root,padding=(8,3));labbar.pack(fill="x")
        ttk.Label(labbar,text="Laboratorio",foreground=MUTED).pack(side="left",padx=(4,8))
        for label,fn in [("Demo DOM",self.demo_dom),("JavaScript",self.run_js),("JS + SRI",lambda:self.run_js(True)),("Evento DOM",self.run_event),("Sessione test",self.start_session),("Login POST test",self.session_login),("Chiudi sessione",self.end_session),("Streaming",self.start_stream),("Stop media",self.stop_media)]:
            ttk.Button(labbar,text=label,command=fn).pack(side="left",padx=2)
        self.findbar=ttk.Frame(root,padding=(12,3))
        self.find=tk.StringVar();self.find_count=tk.StringVar(value="")
        ttk.Label(self.findbar,text="Trova nella pagina").pack(side="left")
        self.find_entry=ttk.Entry(self.findbar,textvariable=self.find,width=35);self.find_entry.pack(side="left",padx=6)
        self.find_entry.bind("<Return>",lambda _:self.find_next());self.find.trace_add("write",lambda *_:self.find_all())
        ttk.Label(self.findbar,textvariable=self.find_count).pack(side="left",padx=5)
        ttk.Button(self.findbar,text="Successivo",command=self.find_next).pack(side="left")
        ttk.Button(self.findbar,text="Chiudi",command=self.toggle_find).pack(side="left",padx=6)
        self.notebook=ttk.Notebook(root);self.notebook.pack(fill="both",expand=True,padx=10,pady=5)
        self.notebook.bind("<<NotebookTabChanged>>",lambda _:self.sync())
        footer=tk.Frame(root,bg=NAV,padx=12,pady=7);footer.pack(fill="x")
        self.status=tk.StringVar(value="Pronto")
        tk.Label(footer,textvariable=self.status,bg=NAV,fg=PAPER,anchor="w").pack(fill="x")
        for shortcut,fn in [("<Control-l>",self.focus_url),("<Control-t>",self.new_tab),("<Control-w>",self.close_tab),("<Alt-Left>",lambda:self.move(-1)),("<Alt-Right>",lambda:self.move(1)),("<F5>",self.refresh),("<Control-d>",self.toggle_bookmark),("<Control-f>",self.toggle_find)]:
            root.bind(shortcut,lambda e,f=fn:(f(),"break")[1])
        root.protocol("WM_DELETE_WINDOW",self.shutdown)
        self.new_tab();root.after(60,self.poll)
    def active(self):return self.tabs.get(self.notebook.select())
    def new_tab(self,url=None):
        if len(self.tabs)>=MAX_TABS:self.status.set("Limite di 8 schede");return
        t=Tab(self.notebook);key=str(t.frame);self.tabs[key]=t
        self.notebook.add(t.frame,text="Nuova scheda");self.notebook.select(t.frame)
        self.render(t);self.sync();self.focus_url()
        if url:self.navigate(t,url)
        return t
    def close_tab(self):
        t=self.active()
        if not t:return
        if t.session:t.session.close();t.session=None
        key=str(t.frame);self.notebook.forget(t.frame);del self.tabs[key];t.frame.destroy()
        if not self.tabs:self.new_tab()
        self.sync()
    def focus_url(self):self.entry.focus_set();self.entry.selection_range(0,"end")
    def sync(self):
        t=self.active()
        if not t:return
        p=t.state.page
        self.zoom_label.set(str(t.zoom)+"%")
        self.url.set(p.url)
        self.back.configure(state="normal" if t.state.index>0 else "disabled")
        self.forward.configure(state="normal" if t.state.index<len(t.state.history)-1 else "disabled")
        self.reload.configure(state="normal" if p.url and not self.busy else "disabled")
        self.go_btn.configure(state="disabled" if self.busy else "normal")
        self.star.configure(text="★" if p.url in self.bookmarks else "☆",state="normal" if p.url else "disabled")
        if not self.busy:self.status.set("DOM derivato · script isolati · nessuna attestazione" if p.kind=="dom" else "Sessione HTTP sperimentale · dati solo in RAM" if p.session_mode else ("HTTPS · "+urlsplit(p.url).hostname+" · contenuto non verificato") if p.url else "Pronto · nessuna richiesta automatica")
        if self.findbar.winfo_ismapped():self.find_all()
    def provider_changed(self):
        if self.provider.get()=="SearXNG":
            s=simpledialog.askstring("Ricerca SearXNG","Indirizzo HTTPS di un'istanza autorizzata con API JSON:",initialvalue=self.searx,parent=self.root)
            if not s:self.provider.set("Wikipedia IT");return
            try:
                base=address(s);p=urlsplit(base)
                if p.path!="/" or p.query:raise NavError("INDIRIZZO_BASE_RICHIESTO")
                self.searx=base
            except NavError:messagebox.showwarning("SearXNG","Indirizzo base HTTPS non valido.",parent=self.root);self.provider.set("Wikipedia IT")
    def go(self):
        if self.busy:return
        t=self.active()
        if not t:return
        try:kind,value=classify(self.url.get())
        except NavError as e:self.status.set(str(e));return
        if kind=="url":self.navigate(t,value)
        else:
            provider=self.provider.get();searx=self.searx
            if len(value)>200:self.status.set("Ricerca troppo lunga");return
            if not messagebox.askyesno("Ricerca esterna","Inviare la ricerca a "+provider+"?\nNon inserire dati personali o riservati.",parent=self.root):return
            self.task(t,lambda:results_page(value,provider,search_web(value,provider,searx)),lambda page:self.commit(t,page),False)
    def navigate(self,t,url,replace=False):
        if self.busy:return
        try:u=address(url)
        except NavError as e:self.status.set(str(e));return
        if t==self.active():self.url.set(u)
        if t.session and scope(u)==t.session.origin:
            t.pending_auth_url=u;session=t.session
            self.task(t,lambda:page_from_resource(session.request(u),True),lambda page:self.commit(t,page,replace),False)
        else:
            if t.session:
                t.session.close();t.session=None;t.state=TabState();self.render(t);self.sync()
            self.task(t,lambda:open_page(u),lambda page:self.commit(t,page,replace),True)
    def task(self,t,work,done,redirect):
        if self.busy:return
        revision=t.rev
        self.busy=True;self.go_btn.configure(state="disabled");self.reload.configure(state="disabled")
        self.status.set("Richiesta HTTPS in corso…")
        def run():
            try:self.jobs.put((t,revision,done,work(),None,redirect))
            except NavError as e:self.jobs.put((t,revision,done,None,e,redirect))
            except Exception:self.jobs.put((t,revision,done,None,NavError("OPERAZIONE_NON_RIUSCITA"),redirect))
        threading.Thread(target=run,daemon=True).start()
    def poll(self):
        try:
            proc,err=self.player_results.get_nowait();self.players.discard(proc);self.stream_players.discard(proc)
            if err:self.status.set(err)
        except queue.Empty:pass
        try:
            t,revision,done,result,error,redirect=self.jobs.get_nowait();self.busy=False
            if str(t.frame) in self.tabs and t.rev==revision:
                if error:
                    self.sync();self.status.set(str(error))
                    if error.code=="SESSIONE_BASIC_RICHIESTA" and t.session:self.basic_dialog(t)
                    elif redirect and error.code=="REDIRECT_ALTRO_DOMINIO":
                        if messagebox.askyesno("Cambio dominio","Aprire esplicitamente questo indirizzo?\n\n"+error.detail,parent=self.root):self.navigate(t,error.detail)
                    else:messagebox.showwarning("PENSAI Browser",str(error),parent=self.root)
                else:done(result)
            else:self.sync();self.status.set("Richiesta terminata · pagina non più attiva")
            if not self.busy:
                self.go_btn.configure(state="normal")
                active=self.active()
                self.reload.configure(state="normal" if active and active.state.page.url else "disabled")
        except queue.Empty:pass
        self.root.after(70,self.poll)
    def commit(self,t,page,replace=False):
        t.rev+=1;old=t.state.page;t.state.visit(page,replace);self.render(t)
        if t==self.active():
            self.sync()
            if replace and old.url==page.url and old.digest:self.status.set("Ricaricato · "+("byte invariati" if old.digest==page.digest else "byte cambiati"))
    def render(self,t):
        p=t.state.page;w=t.text;t.images=[];t.rendered_page=p
        w.configure(state="normal")
        w.delete("1.0","end")
        for tag in w.tag_names():
            if tag not in ("sel","find","find_current"):w.tag_delete(tag)
        fonts={};links={}
        sizes={"form":12,"h1":26,"h2":20,"h3":16,"h4":14,"h5":13,"h6":12,"normal":12,"code":11,"quote":12,"muted":10,"rule":12,"image":11}
        for i,s in enumerate(p.spans):
            role=s.role if s.role in sizes else "normal";style=(role,s.bold,s.italic,s.color,bool(s.link or s.image or s.form>=0),s.size,s.align,s.underline,s.background,s.indent,s.line_gap)
            if style not in fonts:
                tag="style"+str(len(fonts));fonts[style]=tag
                font=("DejaVu Sans Mono" if role=="code" else "DejaVu Sans",max(8,round((s.size or sizes[role])*t.zoom/100)),"bold" if s.bold or role.startswith("h") else "normal","italic" if s.italic or role=="quote" else "roman")
                fg="#176d78" if s.link or s.image or s.form>=0 else s.color or (MUTED if role in {"muted","rule"} else INK)
                w.tag_configure(tag,font=font,foreground=fg,underline=bool(s.link or s.image or s.form>=0 or s.underline),justify=s.align or "left",background=s.background or PAPER,lmargin1=s.indent,lmargin2=s.indent,spacing1=5 if role.startswith("h") else 1,spacing3=(5 if role.startswith("h") else 2)+s.line_gap)
            tag=fonts[style]; tags=[tag]
            if s.link or s.image or s.form>=0:
                click="action"+str(i);tags.append(click)
                if s.form>=0:
                    w.tag_bind(click,"<Button-1>",lambda e,t=t,p=p,i=s.form:self.open_form(t,p,i))
                elif s.image:
                    w.tag_bind(click,"<Button-1>",lambda e,t=t,s=s,click=click,p=p:self.load_image(t,p,s.image,click))
                else:
                    w.tag_bind(click,"<Button-1>",lambda e,t=t,u=s.link:self.new_tab(u) if e.state&4 else self.navigate(t,u))
                w.tag_bind(click,"<Enter>",lambda e,w=w,u=s.link or s.image or "Modulo GET":(w.configure(cursor="hand2"),self.status.set(u)))
                w.tag_bind(click,"<Leave>",lambda e,w=w:w.configure(cursor="arrow"))
            w.insert("end",s.text,tuple(tags))
        if not p.spans:w.insert("end","Nessun contenuto statico leggibile. Il sito potrebbe richiedere JavaScript.")
        w.tag_raise("find");w.tag_raise("find_current");w.configure(state="disabled")
        self.notebook.tab(t.frame,text=clean(p.title,30) or "Pagina")
    def load_image(self,t,page,url,tag):
        if self.busy or t.state.page is not page or len(t.images)>=8 or page.session_mode or page.kind=="dom" or (page.csp and page.kind=="web"):return
        number=1
        if page.kind=="pdf":
            number=simpledialog.askinteger("Pagina PDF","Numero della pagina (1–300):",minvalue=1,maxvalue=300,initialvalue=1,parent=self.root)
            if number is None:return
        def work():
            kind="page" if page.kind in {"image","pdf"} else "image"
            r=fetch(url,kind,page.url)
            if page.kind in {"image","pdf"} and r.digest!=page.digest:raise NavError("DOCUMENTO_CAMBIATO_RICARICARE")
            return decode_document(r.body,"pdfpage" if page.kind=="pdf" else "image",r.media,number)
        def done(data):
            if t.state.page is not page:return
            w=t.text;ranges=w.tag_ranges(tag)
            if not ranges:return
            try:
                image=tk.PhotoImage(data=data,format="PPM")
                w.configure(state="normal");start,end=ranges[:2]
                # Keep the PDF link for subsequent page selections.
                if page.kind=="pdf":w.image_create(end,image=image)
                else:w.delete(start,end);w.image_create(start,image=image)
                w.configure(state="disabled");t.images.append(image);self.status.set("Visualizzazione caricata su richiesta")
            except tk.TclError:self.status.set("Immagine non visualizzabile")
        self.task(t,work,done,False)
    def change_zoom(self,delta):
        t=self.active()
        if t:t.zoom=max(70,min(180,t.zoom+delta));self.render(t);self.sync()
    def load_styles(self):
        t=self.active()
        if not t or not t.state.page.style_urls or self.busy or t.state.page.session_mode or t.state.page.kind=="dom":self.status.set("Nessun foglio CSS esterno disponibile");return
        p=t.state.page
        if messagebox.askyesno("Stili CSS","Caricare "+str(len(p.style_urls))+" fogli CSS dello stesso dominio? Nessun @import o risorsa CSS viene eseguito.",parent=self.root):
            self.task(t,lambda:with_external_styles(p),lambda new:self.commit(t,new,True),False)
    def open_form(self,t,p,i):
        if self.busy or t.session or t.state.page is not p or p.csp or not 0<=i<len(p.forms):return
        form=p.forms[i]
        if not form.valid:return
        values={}
        for name,label in form.fields:
            val=simpledialog.askstring("Modulo GET",label+" ("+name+")\nNon inserire dati personali o credenziali.",parent=self.root)
            if val is None:return
            values[name]=val
        try:u=form_url(form,values)
        except NavError as e:self.status.set(str(e));return
        if messagebox.askyesno("Invia ricerca GET","Inviare questo indirizzo al sito?\n"+u,parent=self.root):self.navigate(t,u)
    def download(self):
        t=self.active()
        if not t or self.busy or t.session:return
        try:u=address(self.url.get() or t.state.page.url)
        except NavError as e:self.status.set(str(e));return
        suggested=clean(urlsplit(u).path.rsplit("/",1)[-1],100) or "documento"
        path=filedialog.asksaveasfilename(parent=self.root,initialfile=suggested)
        if not path:return
        if not messagebox.askyesno("Salva risorsa","Scaricare il file (max 16 MiB) senza eseguirlo? Il file potrebbe non essere affidabile.",parent=self.root):return
        def done(r):
            try:
                save_download(Path(path),r.body)
                self.status.set("File salvato · SHA-256 "+r.digest)
                messagebox.showinfo("Download","File salvato senza apertura automatica.\nSHA-256: "+r.digest,parent=self.root)
            except OSError:messagebox.showwarning("Download","File esistente o destinazione non accessibile; nessuna sovrascrittura.",parent=self.root)
        self.task(t,lambda:fetch(u,"download"),done,False)
    def play_media(self):
        t=self.active()
        if not t or self.busy or t.session:return
        if len(self.players)>=1:self.status.set("Chiudi il player prima di avviarne un altro");return
        try:u=address(self.url.get() or t.state.page.url)
        except NavError as e:self.status.set(str(e));return
        if not messagebox.askyesno("Riproduzione locale","Scaricare un media compatibile (max 16 MiB) e avviare FFplay senza accesso a URL esterni? Max 120 secondi.",parent=self.root):return
        def done(r):
            try:proc=start_player(r.body,r.media)
            except NavError as e:self.status.set(str(e));return
            self.players.add(proc);self.status.set("Media inviato al player locale")
            def feed():
                err=""
                try:
                    proc.communicate(r.body,timeout=120)
                    if proc.returncode:err="Riproduzione conclusa o formato non compatibile"
                except subprocess.TimeoutExpired:
                    streaming.stop(proc);proc.communicate();err="Riproduzione fermata al limite temporale"
                except OSError:err="Player non disponibile"
                self.player_results.put((proc,err))
            threading.Thread(target=feed,daemon=True).start()
        def work():
            r=fetch(u,"media")
            p=t.state.page
            if p.kind=="media" and p.url==r.url and p.digest and p.digest!=r.digest:raise NavError("MEDIA_CAMBIATO_RICARICARE")
            return r
        self.task(t,work,done,False)
    def demo_dom(self):
        if self.busy:return
        t=self.new_tab()
        if not t:return
        raw="""<h1>Demo DOM PENSAI</h1><p id="msg">Stato iniziale</p><button id="azione">Evento di prova</button><script>document.getElementById("msg").textContent="JavaScript funzionante";document.getElementById("azione").addEventListener("click",function(){document.getElementById("msg").textContent="Evento clic eseguito";});</script>"""
        page=Page("Demo DOM locale",spans=[Span("Demo DOM sintetica senza rete\n","h1",True),Span("Premi JavaScript, poi Evento DOM (ID azione).")],raw_html=raw,kind="demo")
        self.commit(t,page)
    def run_js(self,external=False):
        t=self.active()
        if not t or self.busy or t.session or not t.state.page.raw_html:return
        p=t.state.page
        if p.csp:
            self.status.set("CSP presente: esecuzione JavaScript rifiutata");return
        prompt="Scaricare ed eseguire script classici same-host con hash SRI verificato, oltre agli inline? Nessun accesso di JS a rete, file o cookie." if external else "Eseguire soltanto gli script inline compatibili in un nuovo processo con seccomp? Il risultato sarà una vista DOM sperimentale, senza rete, file, cookie o login."
        if messagebox.askyesno("JavaScript isolato",prompt,parent=self.root):
            self.task(t,lambda:dom_page(p,external=external),lambda q:self.commit(t,q),False)
    def run_event(self):
        t=self.active()
        if not t or self.busy or t.state.page.kind!="dom" or not t.state.page.js_ids:return
        p=t.state.page
        node=simpledialog.askstring("Evento DOM","ID di un elemento con evento click (nuova esecuzione da zero):\n"+", ".join(p.js_ids[:30]),parent=self.root)
        if node not in p.js_ids:return
        self.task(t,lambda:dom_page(p,node),lambda q:self.commit(t,q,True),False)
    def start_session(self):
        t=self.active()
        if not t or self.busy:return
        if not messagebox.askyesno("Sessione sperimentale","Solo siti di test e account dimostrativi autorizzati. Niente credenziali reali o servizi sensibili. Cookie e Basic solo in RAM, stesso host; nessun JavaScript.",parent=self.root):return
        url=simpledialog.askstring("Sessione HTTP di test","URL HTTPS del servizio di prova:",initialvalue=self.url.get(),parent=self.root)
        if not url:return
        try:u=address(url)
        except NavError as e:self.status.set(str(e));return
        if t.session:t.session.close()
        t.session=Session(u);t.state=TabState();self.render(t);self.navigate(t,u)
    def basic_dialog(self,t):
        if not t.session:return
        u=t.session.challenge_url if t.session else t.pending_auth_url
        if not messagebox.askyesno("HTTP Basic di test","Il server ha risposto con una richiesta HTTP Basic. Inserire esclusivamente credenziali di prova?",parent=self.root):
            self.end_session(t);return
        user=simpledialog.askstring("HTTP Basic test","Utente di prova:",parent=self.root)
        if user is None:self.end_session(t);return
        pwd=simpledialog.askstring("HTTP Basic test","Password di prova:",show="*",parent=self.root)
        if pwd is None:self.end_session(t);return
        session=t.session
        self.task(t,lambda:page_from_resource(session.authenticate(u,user,pwd),True),lambda p:self.commit(t,p),False)
    def session_login(self):
        t=self.active()
        if t and t.state.page.csp:self.status.set("Policy del documento: form disabilitati");return
        if not t or self.busy or not t.session or not t.state.page.session_mode:return
        p=t.state.page
        self.task(t,lambda:login_forms(p.raw_html,p.url,p.csp),lambda forms:self.session_login_forms(t,p,forms),False)
    def session_login_forms(self,t,p,forms):
        if self.busy or not t.session or t.state.page is not p:return
        if not forms:self.status.set("Nessun modulo POST password same-host supportato");return
        index=0
        if len(forms)>1:
            val=simpledialog.askinteger("Moduli POST","Seleziona modulo 1–"+str(len(forms)),minvalue=1,maxvalue=len(forms),parent=self.root)
            if val is None:return
            index=val-1
        form=forms[index]
        if not messagebox.askyesno("Login di test","Modulo same-host: "+form.action+"\nCampi: "+", ".join(n for n,_,_ in form.fields)+"\nUsare soltanto un account di prova. I campi hidden dichiarati dal server saranno inviati.",parent=self.root):return
        values={}
        for name,typ,default in form.fields:
            if typ=="hidden":values[name]=default;continue
            val=simpledialog.askstring("Campo di test",name,show="*" if typ=="password" else "",parent=self.root)
            if val is None:values.clear();return
            values[name]=val
        if not messagebox.askyesno("Invia POST","Inviare i campi di prova al sito sullo stesso host? Nessun reinvio su redirect cross-host.",parent=self.root):values.clear();return
        session=t.session;t.pending_auth_url=form.action
        def work():
            try:return page_from_resource(session.request(form.action,"POST",values),True)
            finally:values.clear()
        self.task(t,work,lambda page:self.commit(t,page),False)
    def end_session(self,t=None):
        t=t or self.active()
        if not t or not t.session:return
        t.session.close();t.session=None;t.pending_auth_url="";t.state=TabState();t.rev+=1;self.render(t);self.sync()
        self.status.set("Sessione terminata · cookie, Basic e cronologia della scheda rimossi")
    def start_stream(self):
        t=self.active()
        if not t or t.session or self.busy or self.players:return
        try:u=address(self.url.get() or t.state.page.url)
        except NavError as e:self.status.set(str(e));return
        if not messagebox.askyesno("Streaming progressivo","Aprire un media HTTPS diretto, limite 128 MiB / 120 s? HLS VOD MPEG-TS e DASH statico SegmentList/fMP4 in chiaro; niente live, adattivo o DRM. Nessun URL sarà passato al player.",parent=self.root):return
        try:p=streaming.start(u)
        except NavError as e:self.status.set(str(e));return
        self.players.add(p);self.stream_players.add(p);self.status.set("Richiesta streaming in corso · flusso non attestato")
        def feed():
            err=""
            try:
                out,_=p.communicate(json.dumps(u).encode(),timeout=125)
                if p.returncode:err="Streaming interrotto o non compatibile"
            except subprocess.TimeoutExpired:
                streaming.stop(p);p.communicate();err="Streaming fermato al limite"
            except OSError:err="Streaming non disponibile"
            self.player_results.put((p,err or "Streaming terminato"))
        threading.Thread(target=feed,daemon=True).start()
    def stop_media(self):
        for proc in list(self.players):
            try:
                if proc in self.stream_players:streaming.stop(proc)
                else:streaming.stop(proc)
            except OSError:pass
    def shutdown(self):
        for t in self.tabs.values():
            if t.session:t.session.close()
        self.stop_media();self.root.destroy()
    def move(self,d):
        t=self.active()
        if t and t.state.shift(d):t.rev+=1;self.render(t);self.sync()
    def refresh(self):
        t=self.active()
        if t and t.state.page.url:self.navigate(t,t.state.page.url,True)
    def home(self):
        t=self.active()
        if t:self.commit(t,home_page())
    def toggle_bookmark(self):
        t=self.active()
        if not t or t.session or not t.state.page.url or t.state.page.session_mode or t.state.page.kind=="dom":return
        if urlsplit(t.state.page.url).query:self.status.set("Preferiti: URL con query non memorizzato");return
        if not self.bookmarks_ok:self.status.set("Archivio preferiti non valido; nessuna sovrascrittura");return
        p=t.state.page;new=dict(self.bookmarks)
        if p.url in new:del new[p.url]
        elif len(new)<500:new[p.url]=p.title
        else:self.status.set("Limite preferiti raggiunto");return
        try:self.store.save(new);self.bookmarks=new;self.sync()
        except OSError:messagebox.showwarning("Preferiti","Impossibile salvare i preferiti in modo sicuro.",parent=self.root)
    def list_dialog(self,title,rows,open_row):
        win=tk.Toplevel(self.root);win.title(title);win.geometry("690x390")
        box=tk.Listbox(win,font=("DejaVu Sans",11));box.pack(fill="both",expand=True,padx=12,pady=12)
        for label,_ in rows:box.insert("end",label)
        def select():
            s=box.curselection()
            if s:win.destroy();open_row(rows[s[0]][1])
        box.bind("<Double-1>",lambda _:select());ttk.Button(win,text="Apri",command=select).pack(pady=(0,12))
    def show_bookmarks(self):
        self.list_dialog("Preferiti",[(title+" — "+u,u) for u,title in self.bookmarks.items()],lambda u:self.navigate(self.active(),u))
    def show_history(self):
        t=self.active()
        if not t:return
        self.list_dialog("Cronologia della scheda (solo sessione)",[(p.title+" — "+p.url,i) for i,p in enumerate(t.state.history)],lambda i:self.history_jump(t,i))
    def history_jump(self,t,i):
        if str(t.frame) in self.tabs:
            t.rev+=1;t.state.index=i;self.notebook.select(t.frame);self.render(t);self.sync()
    def source_info(self):
        t=self.active()
        if not t or not t.state.page.url:return
        p=t.state.page
        messagebox.showinfo("Provenienza",f"{p.title}\n{p.url}\n\nTLS verificato durante la ricezione originale\nModalità: {p.kind}\nUTC: {p.received}\nByte: {p.bytes_received}\nTipo: {p.media_type or 'documento'}\nCSS acquisiti: {len(p.resource_hashes)}\nSHA-256 (contenuto decodificato): {p.digest}\n\nDirettive: {', '.join(p.restrictions) or 'nessuna rilevata'}\n\nNon verifica identità editoriale, verità o indipendenza.",parent=self.root)
    def toggle_find(self):
        if self.findbar.winfo_ismapped():
            self.findbar.pack_forget();self.find.set("")
        else:self.findbar.pack(fill="x",before=self.notebook);self.find_entry.focus_set();self.find_all()
    def find_all(self):
        t=self.active()
        if not t:return
        w=t.text;w.tag_remove("find","1.0","end");w.tag_remove("find_current","1.0","end");t.find_matches=[];t.find_pos=-1
        q=self.find.get()
        if q:
            start="1.0";count=tk.IntVar()
            while len(t.find_matches)<500:
                idx=w.search(q,start,stopindex="end",nocase=True,count=count)
                if not idx or count.get()<=0:break
                end=w.index(idx+"+"+str(count.get())+"c");w.tag_add("find",idx,end);t.find_matches.append((idx,end));start=end
        self.find_count.set(str(len(t.find_matches))+" corrispondenze" if q else "")
        if t.find_matches:self.find_next()
    def find_next(self):
        t=self.active()
        if not t or not t.find_matches:return
        w=t.text;t.find_pos=(t.find_pos+1)%len(t.find_matches);a,b=t.find_matches[t.find_pos]
        w.tag_remove("find_current","1.0","end");w.tag_add("find_current",a,b);w.see(a)

def main():
    os.umask(0o077)
    root=tk.Tk()
    if "--ui-smoke" in sys.argv:
        with tempfile.TemporaryDirectory() as td:
            app=Browser(root,BookmarkStore(Path(td)/"test"));root.update()
            first=app.active();second=app.new_tab();root.update();assert len(app.tabs)==2
            from render import parse_html
            title,spans,_=parse_html("<title>Outside</title><h1>Test</h1><p>Hello <b>world</b></p><a href='/next'>Next</a>","https://example.org/")
            # Actual Tk widget render and tab-local navigation.
            p=Page("Test","https://example.org/",spans,"a"*64,20,"now");app.commit(second,p);root.update()
            assert "Hello world" in second.text.get("1.0","end")
            app.toggle_bookmark();assert p.url in app.bookmarks
            app.change_zoom(20);assert second.zoom==120;root.update()
            from render import open_page
            fixture=b"<p id='x'>prima</p><script>document.getElementById('x').textContent='DOM OK';</script>"
            original=open_page("https://example.org/",lambda u,k,o:(200,{"content-type":"text/html"},fixture))
            derived=dom_page(original)
            assert "DOM OK" in derived.text
            app.commit(second,derived);root.update();assert "DOM OK" in second.text.get("1.0","end")
            app.move(-1);assert second.state.page.url==p.url
            app.toggle_find();app.find.set("world");root.update();assert len(second.find_matches)==1
            app.move(-1);assert second.state.page.kind=="home";app.move(1);assert second.state.page.url==p.url
            image=tk.PhotoImage(data=b"P6\n1 1\n255\n"+bytes([255,0,0]),format="PPM");assert image.width()==1
            app.notebook.select(first.frame);root.update();assert app.active() is first and first.state.page.kind=="home"
            app.close_tab();root.update();assert len(app.tabs)==1
            root.destroy();print("BROWSER_ACTIVE_UI_SMOKE_OK");return
    Browser(root);root.mainloop()
if __name__=="__main__":main()
