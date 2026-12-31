"""PENSAI Browser 0.1: native tabbed desktop client with an independent renderer."""
import json,os,queue,stat,sys,tempfile,threading,tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from pathlib import Path
from urllib.parse import urlsplit
from engine import address,search_web,NavError,clean
from render import open_page,home_page,results_page,Page,Span
from pngsafe import bounded_png

VERSION="0.1.0"
BG="#edf1f0";NAV="#183e43";ACCENT="#147b76";INK="#18313a";MUTED="#52686d";PAPER="#ffffff"
MAX_TABS=10
MAX_HISTORY=14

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
        self.rendered_page=None;self.rev=0

class Browser:
    def __init__(self,root,store=None):
        self.root=root;self.store=store or BookmarkStore(Path.home()/".local/share/pensai-browser-prototype")
        self.tabs={};self.jobs=queue.Queue();self.busy=False;self.searx=""
        root.title("PENSAI Browser · Prototipo "+VERSION);root.geometry("1280x820");root.minsize(870,580);root.configure(bg=BG)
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
        tk.Label(header,text="PROTOTIPO 0.1   ·   modalità documentale",font=("DejaVu Sans",9),bg=NAV,fg="#d7e8e5").pack(side="right")
        tabbar=ttk.Frame(root,padding=(8,4));tabbar.pack(fill="x")
        ttk.Label(tabbar,text="Schede",foreground=MUTED).pack(side="left",padx=4)
        ttk.Button(tabbar,text="+ Nuova",command=self.new_tab).pack(side="left",padx=4)
        ttk.Button(tabbar,text="Chiudi scheda",command=self.close_tab).pack(side="left")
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
        self.new_tab();root.after(60,self.poll)
    def active(self):return self.tabs.get(self.notebook.select())
    def new_tab(self,url=None):
        if len(self.tabs)>=MAX_TABS:self.status.set("Limite di 10 schede");return
        t=Tab(self.notebook);key=str(t.frame);self.tabs[key]=t
        self.notebook.add(t.frame,text="Nuova scheda");self.notebook.select(t.frame)
        self.render(t);self.sync();self.focus_url()
        if url:self.navigate(t,url)
        return t
    def close_tab(self):
        t=self.active()
        if not t:return
        key=str(t.frame);self.notebook.forget(t.frame);del self.tabs[key];t.frame.destroy()
        if not self.tabs:self.new_tab()
        self.sync()
    def focus_url(self):self.entry.focus_set();self.entry.selection_range(0,"end")
    def sync(self):
        t=self.active()
        if not t:return
        p=t.state.page
        self.url.set(p.url)
        self.back.configure(state="normal" if t.state.index>0 else "disabled")
        self.forward.configure(state="normal" if t.state.index<len(t.state.history)-1 else "disabled")
        self.reload.configure(state="normal" if p.url and not self.busy else "disabled")
        self.go_btn.configure(state="disabled" if self.busy else "normal")
        self.star.configure(text="★" if p.url in self.bookmarks else "☆",state="normal" if p.url else "disabled")
        if not self.busy:self.status.set(("HTTPS · "+urlsplit(p.url).hostname+" · contenuto non verificato") if p.url else "Pronto · nessuna richiesta automatica")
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
            t,revision,done,result,error,redirect=self.jobs.get_nowait();self.busy=False
            if str(t.frame) in self.tabs and t.rev==revision:
                if error:
                    self.sync();self.status.set(str(error))
                    if redirect and error.code=="REDIRECT_ALTRO_DOMINIO":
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
        sizes={"h1":26,"h2":20,"h3":16,"h4":14,"h5":13,"h6":12,"normal":12,"code":11,"quote":12,"muted":10,"rule":12,"image":11}
        for i,s in enumerate(p.spans):
            role=s.role if s.role in sizes else "normal";style=(role,s.bold,s.italic,s.color,bool(s.link or s.image))
            if style not in fonts:
                tag="style"+str(len(fonts));fonts[style]=tag
                font=("DejaVu Sans Mono" if role=="code" else "DejaVu Sans",sizes[role],"bold" if s.bold or role.startswith("h") else "normal","italic" if s.italic or role=="quote" else "roman")
                fg="#176d78" if s.link or s.image else s.color or (MUTED if role in {"muted","rule"} else INK)
                w.tag_configure(tag,font=font,foreground=fg,underline=bool(s.link or s.image),spacing1=5 if role.startswith("h") else 1,spacing3=5 if role.startswith("h") else 2)
            tag=fonts[style]; tags=[tag]
            if s.link or s.image:
                click="action"+str(i);tags.append(click)
                if s.image:
                    w.tag_bind(click,"<Button-1>",lambda e,t=t,s=s,click=click,p=p:self.load_image(t,p,s.image,click))
                else:
                    w.tag_bind(click,"<Button-1>",lambda e,t=t,u=s.link:self.new_tab(u) if e.state&4 else self.navigate(t,u))
                w.tag_bind(click,"<Enter>",lambda e,w=w,u=s.link or s.image:(w.configure(cursor="hand2"),self.status.set(u)))
                w.tag_bind(click,"<Leave>",lambda e,w=w:w.configure(cursor="arrow"))
            w.insert("end",s.text,tuple(tags))
        if not p.spans:w.insert("end","Nessun contenuto statico leggibile. Il sito potrebbe richiedere JavaScript.")
        w.tag_raise("find");w.tag_raise("find_current");w.configure(state="disabled")
        self.notebook.tab(t.frame,text=clean(p.title,30) or "Pagina")
    def load_image(self,t,page,url,tag):
        if self.busy or t.state.page is not page or len(t.images)>=8:return
        def done(data):
            if t.state.page is not page:return
            w=t.text;ranges=w.tag_ranges(tag)
            if not ranges:return
            try:
                image=tk.PhotoImage(data=data,format="PPM")
                w.configure(state="normal");start,end=ranges[:2];w.delete(start,end);w.image_create(start,image=image);w.configure(state="disabled")
                t.images.append(image);self.status.set("Immagine PNG caricata su richiesta")
            except tk.TclError:self.status.set("Immagine non visualizzabile")
        self.task(t,lambda:bounded_png(url,page.url),done,False)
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
        if not t or not t.state.page.url:return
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
        messagebox.showinfo("Provenienza",f"{p.title}\n{p.url}\n\nTLS verificato durante la ricezione\nUTC: {p.received}\nByte: {p.bytes_received}\nSHA-256: {p.digest}\n\nDirettive: {', '.join(p.restrictions) or 'nessuna rilevata'}\n\nNon verifica identità editoriale, verità o indipendenza.",parent=self.root)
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
            app.toggle_find();app.find.set("world");root.update();assert len(second.find_matches)==1
            app.move(-1);assert second.state.page.kind=="home";app.move(1);assert second.state.page.url==p.url
            image=tk.PhotoImage(data=b"P6\n1 1\n255\n"+bytes([255,0,0]),format="PPM");assert image.width()==1
            app.notebook.select(first.frame);root.update();assert app.active() is first and first.state.page.kind=="home"
            app.close_tab();root.update();assert len(app.tabs)==1
            root.destroy();print("BROWSER_UI_SMOKE_OK");return
    Browser(root);root.mainloop()
if __name__=="__main__":main()
