"""Desktop application. External documents are inert text, never rendered as HTML."""
import json
import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from engine import address, read_document, search_web, local_search, NavError, VERSION

BG="#f4f6f8"; INK="#182b3b"; MUTED="#536576"; ACCENT="#176a70"; WHITE="#ffffff"
def save_private(path,obj):
    data=(json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())

class Session:
    def __init__(self):
        self.history=[];self.position=-1;self.visited={};self.bookmarks={}
    def add(self,doc,replace=False):
        if replace and self.position>=0:self.history[self.position]=doc
        else:
            del self.history[self.position+1:];self.history.append(doc)
            self.history=self.history[-30:];self.position=len(self.history)-1
        self.visited[doc.url]=doc
        while len(self.visited)>50:del self.visited[next(iter(self.visited))]
    def move(self,delta):
        n=self.position+delta
        if 0<=n<len(self.history):self.position=n;return self.history[n]
    def current(self):
        return self.history[self.position] if self.position>=0 else None
    def mark(self):
        d=self.current()
        if d and (len(self.bookmarks)<500 or d.url in self.bookmarks):self.bookmarks[d.url]=d.title
    def evidence(self):
        return {"format":"PENSAI_NAVIGATOR_DAILY_SOURCES_1.1","content_truth":"NOT_VERIFIED",
                "independence":"NOT_ESTABLISHED","decision_authorized":False,
                "sources":[d.evidence() for d in self.visited.values()]}

class Daily:
    def __init__(self,root):
        self.root=root;self.session=Session();self.messages=queue.Queue();self.busy=False
        self.result_rows=[];self.link_rows=[];self.saved_rows=[];self.display_doc=None
        root.title("PENSAI Navigator · "+VERSION);root.geometry("1200x790");root.minsize(850,570);root.configure(bg=BG)
        style=ttk.Style(root);style.theme_use("clam")
        style.configure(".",font=("DejaVu Sans",10),background=BG,foreground=INK)
        style.configure("TButton",padding=(10,7));style.configure("Accent.TButton",background=ACCENT,foreground=WHITE)
        style.map("Accent.TButton",background=[("active","#125258"),("disabled","#788f91")])
        style.configure("TNotebook.Tab",padding=(15,9));style.configure("Treeview",rowheight=27,background=WHITE,fieldbackground=WHITE)
        style.configure("Treeview.Heading",font=("DejaVu Sans",10,"bold"))
        header=tk.Frame(root,bg=INK,padx=18,pady=13);header.pack(fill="x")
        tk.Label(header,text="PENSAI  /  NAVIGATOR",font=("DejaVu Sans",16,"bold"),bg=INK,fg=WHITE).pack(side="left")
        tk.Label(header,text="Navigazione documentale autonoma",font=("DejaVu Sans",10),bg=INK,fg="#b7c8d3").pack(side="right")
        toolbar=ttk.Frame(root,padding=(12,10));toolbar.pack(fill="x")
        self.back=ttk.Button(toolbar,text="←",width=3,command=lambda:self.move(-1));self.back.pack(side="left")
        self.forward=ttk.Button(toolbar,text="→",width=3,command=lambda:self.move(1));self.forward.pack(side="left",padx=(4,4))
        self.reload=ttk.Button(toolbar,text="Ricarica",command=self.refresh);self.reload.pack(side="left",padx=(0,8))
        self.url=tk.StringVar()
        entry=ttk.Entry(toolbar,textvariable=self.url,font=("DejaVu Sans",11));entry.pack(side="left",fill="x",expand=True)
        entry.bind("<Return>",lambda _:self.open_url(self.url.get()))
        self.go=ttk.Button(toolbar,text="Apri",style="Accent.TButton",command=lambda:self.open_url(self.url.get()));self.go.pack(side="left",padx=(8,0))
        self.mark_button=ttk.Button(toolbar,text="☆ Salva",command=self.mark);self.mark_button.pack(side="left",padx=(8,0))
        self.tabs=ttk.Notebook(root);self.tabs.pack(fill="both",expand=True,padx=12,pady=(0,8))
        reader=ttk.Frame(self.tabs);search=ttk.Frame(self.tabs);saved=ttk.Frame(self.tabs);evidence=ttk.Frame(self.tabs)
        for panel,label in ((reader,"Lettore"),(search,"Ricerca"),(saved,"Segnalibri"),(evidence,"Fonti")):self.tabs.add(panel,text=label)
        self.reader_tab=reader;self.search_tab=search
        pane=ttk.Panedwindow(reader,orient="horizontal");pane.pack(fill="both",expand=True)
        content=ttk.Frame(pane,padding=10);side=ttk.Frame(pane,padding=10);pane.add(content,weight=4);pane.add(side,weight=2)
        self.title=tk.StringVar(value="Apri una pagina HTTPS")
        ttk.Label(content,textvariable=self.title,font=("DejaVu Sans",19,"bold"),wraplength=620).pack(anchor="w",fill="x",pady=(0,8))
        self.info=tk.StringVar(value="Un indirizzo o una fonte pubblica. Nessun sito viene contattato all'avvio.")
        ttk.Label(content,textvariable=self.info,wraplength=620,foreground=MUTED).pack(anchor="w",fill="x",pady=(0,10))
        self.body=self.textbox(content,("DejaVu Sans",12))
        self.show_text(self.body,"Navigator apre documenti pubblici in HTTPS e ne mostra testo e collegamenti.\n\n"
             "Per iniziare, scrivi un indirizzo nella barra oppure usa Ricerca.\n\n"
             "Le pagine sono lette come testo, senza JavaScript, immagini, cookie o login. I link si aprono soltanto su richiesta. "
             "La provenienza e l'integrità dei byte non dimostrano che ciò che una fonte afferma sia vero.")
        ttk.Label(side,text="Collegamenti",font=("DejaVu Sans",12,"bold")).pack(anchor="w",pady=(0,8))
        self.links=self.make_tree(side,("Titolo / indirizzo",),[340])
        self.links.bind("<Double-1>",lambda _:self.open_selected(self.links,self.link_rows))
        ttk.Button(side,text="Apri collegamento",command=lambda:self.open_selected(self.links,self.link_rows)).pack(fill="x",pady=(8,0))
        searchbar=ttk.Frame(search,padding=12);searchbar.pack(fill="x")
        self.query=tk.StringVar()
        self.provider=tk.StringVar(value="Wikipedia IT")
        self.providers=ttk.Combobox(searchbar,textvariable=self.provider,state="readonly",values=["Wikipedia IT","Wikipedia EN","Crossref","SearXNG","Sessione locale"],width=19)
        self.providers.pack(side="left");self.providers.bind("<<ComboboxSelected>>",lambda _:self.provider_changed())
        qe=ttk.Entry(searchbar,textvariable=self.query);qe.pack(side="left",fill="x",expand=True,padx=8);qe.bind("<Return>",lambda _:self.search())
        self.search_button=ttk.Button(searchbar,text="Cerca",style="Accent.TButton",command=self.search);self.search_button.pack(side="left")
        self.searx=tk.StringVar()
        self.provider_box=ttk.Frame(search,padding=(12,0,12,8));ttk.Label(self.provider_box,text="Istanza SearXNG (HTTPS):").pack(side="left")
        ttk.Entry(self.provider_box,textvariable=self.searx).pack(side="left",fill="x",expand=True,padx=8)
        self.search_help=tk.StringVar()
        ttk.Label(search,textvariable=self.search_help,foreground=MUTED,wraplength=1000,padding=(12,0)).pack(fill="x")
        sr=ttk.Frame(search,padding=12);sr.pack(fill="both",expand=True)
        self.results=self.make_tree(sr,("Titolo","Fonte","URL"),[330,160,480])
        self.results.bind("<Double-1>",lambda _:self.open_selected(self.results,self.result_rows))
        ttk.Button(sr,text="Apri risultato",command=lambda:self.open_selected(self.results,self.result_rows)).pack(anchor="e",pady=(8,0))
        self.provider_changed()
        marks=ttk.Frame(saved,padding=12);marks.pack(fill="both",expand=True)
        ttk.Label(marks,text="Segnalibri della sessione · importazione ed esportazione manuali",foreground=MUTED).pack(anchor="w",pady=(0,8))
        self.saved=self.make_tree(marks,("Titolo","URL"),[360,600]);self.saved.bind("<Double-1>",lambda _:self.open_selected(self.saved,self.saved_rows))
        markbar=ttk.Frame(marks);markbar.pack(fill="x",pady=(8,0))
        ttk.Button(markbar,text="Apri",command=lambda:self.open_selected(self.saved,self.saved_rows)).pack(side="left")
        ttk.Button(markbar,text="Rimuovi",command=self.remove_mark).pack(side="left",padx=5)
        ttk.Button(markbar,text="Importa JSON",command=self.import_marks).pack(side="right")
        ttk.Button(markbar,text="Esporta JSON",command=lambda:self.export({"format":"PENSAI_NAV_BOOKMARKS_1.1","bookmarks":self.session.bookmarks},"segnalibri.json")).pack(side="right",padx=5)
        ev=ttk.Frame(evidence,padding=12);ev.pack(fill="both",expand=True)
        ttk.Label(ev,text="Registro fonti della sessione",font=("DejaVu Sans",15,"bold")).pack(anchor="w")
        ttk.Label(ev,text="Impronte SHA-256 dei byte ricevuti, data e indirizzo; non certificano la verità o l'indipendenza.",foreground=MUTED,wraplength=950).pack(anchor="w",pady=(5,10))
        self.ev_table=self.make_tree(ev,("Titolo","URL","SHA-256","UTC"),[240,340,270,190])
        self.ev_table.bind("<Double-1>",lambda _:self.detail_evidence())
        evbar=ttk.Frame(ev);evbar.pack(fill="x",pady=(8,0))
        ttk.Button(evbar,text="Dettagli",command=self.detail_evidence).pack(side="left")
        ttk.Button(evbar,text="Esporta metadati",command=lambda:self.export(self.session.evidence(),"fonti.json")).pack(side="right")
        self.status=tk.StringVar(value="Pronto · nessuna richiesta in corso")
        footer=tk.Frame(root,bg=INK,padx=12,pady=7);footer.pack(fill="x")
        tk.Label(footer,textvariable=self.status,bg=INK,fg=WHITE,anchor="w").pack(fill="x")
        root.bind("<Control-l>",lambda _:entry.focus_set());root.bind("<Alt-Left>",lambda _:self.move(-1));root.bind("<Alt-Right>",lambda _:self.move(1))
        self.buttons();root.after(50,self.poll)
    def textbox(self,parent,font):
        frame=ttk.Frame(parent);frame.pack(fill="both",expand=True)
        text=tk.Text(frame,wrap="word",font=font,background=WHITE,foreground=INK,padx=14,pady=12,relief="flat",state="disabled",spacing3=5)
        bar=ttk.Scrollbar(frame,command=text.yview);text.configure(yscrollcommand=bar.set);bar.pack(side="right",fill="y");text.pack(fill="both",expand=True)
        return text
    @staticmethod
    def show_text(widget,value):
        widget.configure(state="normal");widget.delete("1.0","end");widget.insert("1.0",value);widget.configure(state="disabled")
    def make_tree(self,parent,cols,widths):
        frame=ttk.Frame(parent);frame.pack(fill="both",expand=True)
        tree=ttk.Treeview(frame,columns=tuple(str(i) for i in range(len(cols))),show="headings",selectmode="browse")
        for i,(label,width) in enumerate(zip(cols,widths)):tree.heading(str(i),text=label);tree.column(str(i),width=width,minwidth=60,stretch=True)
        bar=ttk.Scrollbar(frame,command=tree.yview);tree.configure(yscrollcommand=bar.set);bar.pack(side="right",fill="y");tree.pack(fill="both",expand=True)
        return tree
    @staticmethod
    def fill(tree,rows):
        tree.delete(*tree.get_children())
        for i,row in enumerate(rows):tree.insert("","end",iid=str(i),values=row)
    def buttons(self):
        for widget,enabled in ((self.back,self.session.position>0),(self.forward,self.session.position<len(self.session.history)-1),(self.reload,self.session.current() is not None),(self.mark_button,self.session.current() is not None),(self.go,True),(self.search_button,True)):
            widget.configure(state="normal" if enabled and not self.busy else "disabled")
    def task(self,fn,done,redirect=False):
        if self.busy:return
        self.busy=True;self.buttons();self.status.set("Richiesta HTTPS in corso…")
        def run():
            try:self.messages.put((done,fn(),None,redirect))
            except NavError as e:self.messages.put((done,None,e,redirect))
            except Exception:self.messages.put((done,None,NavError("OPERAZIONE_FALLITA"),redirect))
        threading.Thread(target=run,daemon=True).start()
    def poll(self):
        try:
            done,value,error,redirect=self.messages.get_nowait();self.busy=False;self.buttons()
            if error:
                self.status.set(str(error))
                if redirect and error.code=="REDIRECT_ALTRO_DOMINIO":
                    if messagebox.askyesno("Cambio dominio","Aprire esplicitamente questo indirizzo?\n\n"+error.detail,parent=self.root):self.open_url(error.detail)
                else:messagebox.showwarning("Navigator",str(error),parent=self.root)
            else:done(value)
        except queue.Empty:pass
        self.root.after(70,self.poll)
    def open_url(self,raw,replace=False):
        if self.busy:return
        try:url=address(raw)
        except NavError as e:self.status.set(str(e));messagebox.showwarning("URL",str(e),parent=self.root);return
        self.url.set(url)
        previous=self.session.visited.get(url)
        def done(doc):
            self.session.add(doc,replace);self.render(doc)
            self.status.set("Pagina ricevuta · "+("byte invariati" if previous.sha256==doc.sha256 else "byte cambiati") if previous else "Pagina ricevuta · contenuto non verificato")
        self.task(lambda:read_document(url),done,True)
    def render(self,doc):
        self.display_doc=doc;self.url.set(doc.url);self.title.set(doc.title)
        self.info.set(f"{doc.url}\n{doc.media_type} · {doc.size:,} byte · {doc.fetched_at}")
        self.show_text(self.body,doc.text or "Nessun testo statico leggibile. Questa pagina potrebbe richiedere JavaScript.")
        self.link_rows=doc.links;self.fill(self.links,[(x["title"]+" — "+x["url"],) for x in doc.links])
        self.fill(self.ev_table,[(d.title,d.url,d.sha256,d.fetched_at) for d in self.session.visited.values()]);self.tabs.select(self.reader_tab);self.buttons()
    def move(self,delta):
        if not self.busy:
            doc=self.session.move(delta)
            if doc:self.render(doc);self.status.set("Pagina della sessione · nessuna nuova richiesta")
    def refresh(self):
        d=self.session.current()
        if d:self.open_url(d.url,True)
    def open_selected(self,tree,rows):
        sel=tree.selection()
        if sel:self.open_url(rows[int(sel[0])]["url"])
    def provider_changed(self):
        p=self.provider.get()
        if p=="SearXNG":self.provider_box.pack(fill="x",before=self.results.master.master)
        else:self.provider_box.pack_forget()
        self.search_help.set("Ricerca nella memoria della sessione; nessuna richiesta esterna." if p=="Sessione locale" else
            "La query viene inviata all'istanza SearXNG indicata; deve consentire l'API JSON." if p=="SearXNG" else
            f"La query viene inviata all'API pubblica di {p}. Non è una ricerca di tutto il web. Non inserire dati riservati.")
    def search(self):
        p=self.provider.get();q=self.query.get();sx=self.searx.get();docs=list(self.session.visited.values())
        def done(results):
            self.result_rows=results;self.fill(self.results,[(x["title"],x.get("source",""),x["url"]) for x in results]);self.status.set(f"{len(results)} risultati · {p}")
        self.task(lambda:local_search(q,docs) if p=="Sessione locale" else search_web(q,p,sx),done)
    def mark(self):
        self.session.mark();self.update_marks();self.status.set("Segnalibro nella sessione · esporta per conservarlo")
    def update_marks(self):
        self.saved_rows=[{"url":u,"title":t} for u,t in self.session.bookmarks.items()];self.fill(self.saved,[(x["title"],x["url"]) for x in self.saved_rows])
    def remove_mark(self):
        sel=self.saved.selection()
        if sel:self.session.bookmarks.pop(self.saved_rows[int(sel[0])]["url"],None);self.update_marks()
    def import_marks(self):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[("JSON","*.json")])
        if not path:return
        try:
            with open(path,"rb") as f:raw=f.read(256001)
            if len(raw)>256000:raise ValueError()
            data=json.loads(raw)
            if data.get("format")!="PENSAI_NAV_BOOKMARKS_1.1" or type(data.get("bookmarks")) is not dict or len(data["bookmarks"])>500:raise ValueError()
            new={}
            for u,t in data["bookmarks"].items():
                if not isinstance(t,str) or len(t)>300 or address(u)!=u:raise ValueError()
                new[u]=t
            if len(set(new)|set(self.session.bookmarks))>500:raise ValueError()
            self.session.bookmarks.update(new);self.update_marks()
        except (OSError,ValueError,TypeError,AttributeError):messagebox.showwarning("Segnalibri","File non valido.",parent=self.root)
    def export(self,obj,name):
        path=filedialog.asksaveasfilename(parent=self.root,initialfile=name,defaultextension=".json",filetypes=[("JSON","*.json")])
        if not path:return
        try:save_private(path,obj);self.status.set("File salvato · nessuna trasmissione automatica")
        except OSError:messagebox.showwarning("Esportazione","Impossibile creare un nuovo file. Nessuna sovrascrittura.",parent=self.root)
    def detail_evidence(self):
        sel=self.ev_table.selection()
        if sel:
            d=list(self.session.visited.values())[int(sel[0])]
            messagebox.showinfo("Fonte",f"{d.title}\n{d.url}\n\nSHA-256: {d.sha256}\n{d.fetched_at}\nRestrizioni dichiarate: {', '.join(d.restrictions) or 'nessuna rilevata'}\n\nIl contenuto non è verificato.",parent=self.root)

def main():
    os.umask(0o077)
    root=tk.Tk();app=Daily(root)
    if "--ui-smoke" in sys.argv:
        root.update_idletasks();assert app.session.current() is None
        app.provider.set("SearXNG");app.provider_changed();root.update_idletasks()
        app.provider.set("Sessione locale");app.provider_changed();root.update_idletasks()
        from engine import read_document
        sample=read_document("example.org",get=lambda u,a:(200,{"content-type":"text/html"},b"<title>Test</title><p>Reader body</p><a href='/next'>Next</a>"))
        app.session.add(sample);app.render(sample);root.update_idletasks()
        assert "Reader body" in app.body.get("1.0","end")
        assert len(app.links.get_children())==1 and len(app.ev_table.get_children())==1
        app.mark();assert len(app.saved.get_children())==1
        app.query.set("Reader");app.search();root.update()
        import time
        for _ in range(50):
            root.update()
            if not app.busy:break
            time.sleep(.02)
        assert not app.busy and len(app.results.get_children())==1
        root.destroy();print("UI_SMOKE_OK");return
    root.mainloop()
if __name__=="__main__":main()
