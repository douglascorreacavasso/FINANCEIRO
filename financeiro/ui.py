from datetime import date
from pathlib import Path
import json,uuid
import tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
from .ledger import Ledger,LedgerError,display
from .files import parse_import,write_report,read_report
from .arena_ui import ArenaView

BG='#0b1924'; PANEL='#122b37'; LINE='#345463'; ACCENT='#10cdb0'; TEXT='#e1f2f6'; MUTED='#a9c6cd'
ROOT=Path(__file__).resolve().parents[1]
def seed_demo(ledger):
    for k,n,c in [('demo-brl','Carteira demo','BRL'),('demo-usd','Conta fictícia USD','USD')]:ledger.add_account(k,n,c)
    if not ledger.rules():
        ledger.add_rule('mercado','mercado','Alimentação',20,'2026-01-01',source='fixture fictícia')
        ledger.add_rule('salario','salário','Renda',20,'2026-01-01',source='fixture fictícia')
    for i,(a,c,d,v,k) in enumerate([('demo-brl','BRL','Salário fictício','4500','income'),('demo-brl','BRL','Mercado fictício','123.45','expense'),('demo-brl','BRL','Transporte fictício','80','expense'),('demo-brl','BRL','Livros fictícios','49.90','expense'),('demo-usd','USD','Receita fictícia','20','income')]):
        ledger.add_manual({'account':a,'currency':c,'description':d,'amount':v,'kind':k,'day':f'2026-12-{i+1:02}'},'demo-'+str(i))
class App:
    def __init__(self,root,ledger,demo=False):
        self.root=root;self.ledger=ledger;self.demo=demo;self.current=0;self.filter=None;self.export_data=None
        root.title('FINANCEIRO · Planilha Viva');root.geometry('1240x710');root.minsize(1120,680);root.configure(bg=BG);root.overrideredirect(True)
        try:self.icon=tk.PhotoImage(file=str(ROOT/'assets/financeiro.png'));root.iconphoto(True,self.icon)
        except tk.TclError:self.icon=None
        style=ttk.Style(root);style.theme_use('clam')
        style.configure('TFrame',background=BG);style.configure('Panel.TFrame',background=PANEL)
        style.configure('TLabel',background=BG,foreground=TEXT,font=('Segoe UI',11));style.configure('Panel.TLabel',background=PANEL,foreground=TEXT)
        style.configure('Accent.TLabel',background=PANEL,foreground=ACCENT,font=('Segoe UI',11,'bold'))
        style.configure('Title.TLabel',background=BG,foreground=TEXT,font=('Segoe UI',23,'bold'))
        style.configure('TButton',background=PANEL,foreground=TEXT,bordercolor=LINE,font=('Segoe UI',11,'bold'),padding=(10,6))
        style.map('TButton',background=[('active',LINE),('disabled','#18232b')],foreground=[('disabled','#76929a')])
        style.configure('Primary.TButton',background=ACCENT,foreground=BG,bordercolor=ACCENT)
        style.map('Primary.TButton',background=[('active','#56e0ce')])
        style.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=TEXT,rowheight=32,font=('Segoe UI',10),bordercolor=LINE)
        style.configure('Treeview.Heading',background=BG,foreground=TEXT,font=('Segoe UI',10,'bold'))
        style.map('Treeview',background=[('selected','#167d77')])
        style.configure('TEntry',fieldbackground=BG,foreground=TEXT,insertcolor=TEXT)
        style.configure('TCombobox',fieldbackground=BG,foreground=TEXT)
        style.configure('TNotebook',background=BG)
        top=ttk.Frame(root,padding=(18,14));top.pack(fill='x');ttk.Label(top,text='FINANCEIRO',foreground=ACCENT,font=('Segoe UI',19,'bold')).pack(side='left')
        ttk.Button(top,text='×',width=3,command=root.destroy).pack(side='right',padx=(5,0))
        ttk.Button(top,text='—',width=3,command=self.minimize).pack(side='right')
        self.header=ttk.Label(top,text='P01-T01  |  LOCAL',foreground=MUTED);self.header.pack(side='right',padx=10)
        top.bind('<ButtonPress-1>',self.start_drag);top.bind('<B1-Motion>',self.drag)
        root.bind('<Map>',self.restore_style,add='+')
        self.title=ttk.Label(root,text='Planilha viva',style='Title.TLabel');self.title.pack(anchor='w',padx=20)
        bar=ttk.Frame(root,style='Panel.TFrame',padding=10);bar.pack(fill='x',padx=20,pady=12)
        self.tabs=[]
        for i,label in enumerate(('Planilha viva','Regras & contas','Exportação & ponte')):
            b=ttk.Button(bar,text=label,command=lambda x=i:self.show(x));b.pack(side='left',padx=4);self.tabs.append(b)
        ttk.Label(bar,text='MODELO FICTÍCIO' if demo else 'ARQUIVO LOCAL · SEM BANCO CONECTADO',style='Panel.TLabel',foreground=MUTED).pack(side='right')
        self.arena_button=ttk.Button(bar,text='ARENA',command=lambda:self.show(3));self.arena_button.pack(side='left',padx=4)
        self.impostos_button=ttk.Button(bar,text="IMPOSTOS · revisão",command=lambda:self.show(4));self.impostos_button.pack(side="left",padx=4)
        self.nav=ttk.Frame(root,padding=(20,8));self.nav.pack(side='bottom',fill='x')
        self.body=ttk.Frame(root,padding=(20,0));self.body.pack(fill='both',expand=True)
        self.previous=ttk.Button(self.nav,text='← Voltar',command=lambda:self.show(max(0,self.current-1)));self.previous.pack(side='left')
        self.next=ttk.Button(self.nav,text='Avançar →',style='Primary.TButton',command=lambda:self.show(0 if self.current in (3,4) else (self.current+1)%3));self.next.pack(side='right')
        self.month=tk.StringVar(value='2026-12' if demo else date.today().strftime('%Y-%m'));self.status=tk.StringVar(value='Pronto')
        self.show(0)
    def start_drag(self,event):self._drag=(event.x_root-self.root.winfo_x(),event.y_root-self.root.winfo_y())
    def drag(self,event):
        if hasattr(self,'_drag'):self.root.geometry(f'+{event.x_root-self._drag[0]}+{event.y_root-self._drag[1]}')
    def minimize(self):
        self._minimizing=True;self.root.overrideredirect(False);self.root.iconify()
    def restore_style(self,event):
        if event.widget is self.root and getattr(self,'_minimizing',False) and self.root.state()=='normal':
            self._minimizing=False;self.root.after_idle(lambda:self.root.overrideredirect(True))
    def button(self,parent,label,callback,primary=False):
        return ttk.Button(parent,text=label,command=lambda:self.safe(callback),style='Primary.TButton' if primary else 'TButton')
    def safe(self,fn):
        try:fn()
        except Exception as e:self.status.set(str(e)[:160]);messagebox.showerror('Revisão necessária',str(e),parent=self.root)
    def show(self,index):
        if index==4:
            from .impostos_review_ui import ImpostosReviewView
            self.current=4;self.title.config(text="IMPOSTOS | Revisão estrutural");self.header.config(text="P02 | FIXTURE");self.previous.config(state="normal");self.next.config(text="Voltar à planilha")
            for w in self.body.winfo_children():w.destroy()
            self.impostos_view=ImpostosReviewView(self.body)
            return
        if index==3:
            self.current=3;self.title.config(text='ARENA | Laboratório virtual');self.header.config(text='P37-T01 | DIDÁTICO');self.previous.config(state='normal');self.next.config(text='Voltar à planilha')
            for w in self.body.winfo_children():w.destroy()
            self.arena_view=ArenaView(self.body)
            return
        self.current=index; self.title.config(text=('Planilha viva','Regras & contas','Exportação & ponte')[index]);self.header.config(text=f'P01-T0{index+1}  |  LOCAL');self.previous.config(state='disabled' if index==0 else 'normal');self.next.config(text='Voltar à planilha →' if index==2 else 'Avançar →')
        for w in self.body.winfo_children():w.destroy()
        self.body.columnconfigure(0,weight=0,minsize=225);self.body.columnconfigure(1,weight=1);self.body.columnconfigure(2,weight=0,minsize=215);self.body.rowconfigure(0,weight=1)
        left=ttk.Frame(self.body,style='Panel.TFrame',padding=12);left.grid(row=0,column=0,sticky='nsew',padx=(0,12))
        mid=ttk.Frame(self.body,style='Panel.TFrame',padding=14);mid.grid(row=0,column=1,sticky='nsew',padx=(0,12))
        right=ttk.Frame(self.body,style='Panel.TFrame',padding=12);right.grid(row=0,column=2,sticky='nsew')
        ttk.Label(left,text='CONTROLES',style='Accent.TLabel').pack(anchor='w',pady=(0,12))
        ttk.Label(mid,text='ÁREA DE TRABALHO',style='Accent.TLabel').pack(anchor='w',pady=(0,10))
        ttk.Label(right,text='ESTADO / PROVA',style='Accent.TLabel').pack(anchor='w',pady=(0,12))
        ttk.Label(right,textvariable=self.status,style='Panel.TLabel',wraplength=180).pack(anchor='w',pady=8)
        ttk.Label(right,text=f'Revisão: {self.ledger.revision()}\nHistórico: {"verificado" if self.ledger.verify_chain() else "divergente"}',style='Panel.TLabel',wraplength=180).pack(anchor='w',pady=8)
        if index in (0,2):
            ttk.Label(left,text='Período (AAAA-MM)',style='Panel.TLabel').pack(anchor='w')
            ttk.Entry(left,textvariable=self.month,width=16).pack(fill='x',pady=4)
            self.button(left,'Filtrar período',lambda:self.show(index)).pack(fill='x',pady=4)
        if index==0:
            b=ttk.Button(left,text='Ditar · ORFEU não ligado',state='disabled');b.pack(fill='x',pady=4)
            for label,fn,primary in [('Nova linha',self.new_entry,True),('Revisar pendência',self.review,False),('Estornar linha',self.reverse,False),('Todos / gastos / ganhos',self.cycle_filter,False),('Importar com prévia',self.import_file,False)]:
                self.button(left,label,fn,primary).pack(fill='x',pady=4)
            self.button(left,'Saldo escritural por conta',self.book_balance).pack(fill='x',pady=4)
            rows=self.ledger.entries(self.month.get(),self.filter)
            self.table=self.grid(mid,('Dia','Lançamento','Conta','Moeda','Valor','Categoria','Revisão'),(85,170,106,60,90,110,95))
            for r in rows:self.table.insert('','end',iid=r['id'],values=(r['day'],r['description'],r['account'],r['currency'],display(r['amount_minor']),r['effective_category'],r['effective_review']))
            self.button(right,'Ver evidência',self.evidence).pack(fill='x',side='bottom')
            for c,v in self.ledger.summary(self.month.get()).items():
                ttk.Label(right,text=f'{c}  |  Movimento {display(v["balance_minor"])}\nE {display(v["income_minor"])}  S {display(v["expense_minor"])}\nEstorno {display(v["reversal_minor"])} | Pend. {v["pending"]}',style='Panel.TLabel',font=('Segoe UI',10),wraplength=190).pack(anchor='w',pady=8)
        elif index==1:
            for label,fn,primary in [('Nova regra',self.new_rule,True),('Nova conta',self.new_account,False),('Vigência / versões',lambda:self.show(1),False),('Revisar classificação',lambda:self.show(0),False)]:
                self.button(left,label,fn,primary).pack(fill='x',pady=4)
            ttk.Label(mid,text='Contas imutáveis · moeda explícita',style='Panel.TLabel').pack(anchor='w')
            a=self.grid(mid,('ID','Conta','Moeda'),(110,200,75),height=4)
            for r in self.ledger.accounts():a.insert('','end',values=(r['id'],r['name'],r['currency']))
            ttk.Label(mid,text='Regras versionadas · prioridade / vigência',style='Panel.TLabel').pack(anchor='w',pady=9)
            b=self.grid(mid,('Regra','Versão','Contém','Categoria','Prioridade','De','Até'),(85,60,105,115,70,90,90),height=5)
            for r in self.ledger.rules():b.insert('','end',values=(r['id'],r['version'],r['query'],r['category'],r['priority'],r['valid_from'],r['valid_to'] or 'aberta'))
            ttk.Label(right,text='Nenhuma regra fiscal vigente presumida.\nFábrica de Regras: integração pendente.',style='Panel.TLabel',wraplength=180).pack(anchor='w',pady=12)
        else:
            self.button(left,'Prévia de campos',lambda:self.show(2),True).pack(fill='x',pady=4)
            self.button(left,'Gerar XLSX',lambda:self.export('.xlsx')).pack(fill='x',pady=4)
            self.button(left,'Gerar JSON',lambda:self.export('.json')).pack(fill='x',pady=4)
            if self.demo:self.button(left,'Conferir relatório fictício',self.reconcile_report).pack(fill='x',pady=4)
            self.export_data=self.ledger.export_preview(self.month.get())
            self.table=self.grid(mid,('Dia','Conta','Moeda','Centavos','Revisão'),(100,150,70,120,130))
            for r in self.export_data['rows']:self.table.insert('','end',values=(r['day'],r['account'],r['currency'],r['amount_minor'],r['effective_review']))
            ttk.Label(right,text='Prévia SHA\n'+self.export_data['sha256'],style='Panel.TLabel',wraplength=180).pack(anchor='w',pady=8)
            ttk.Label(right,text='IMPOSTOS: ponte documental, sem cálculo, declaração ou transmissão.',style='Panel.TLabel',wraplength=180).pack(anchor='w')
    def book_balance(self,visible=True):
        snap=self.ledger.book_balance_snapshot(self.month.get())
        win=tk.Toplevel(self.root);win.withdraw();win.title("Saldo escritural — somente movimentos registrados");win.configure(bg=BG)
        panel=ttk.Frame(win,style='Panel.TFrame',padding=12);panel.pack(fill='both',expand=True)
        ttk.Label(panel,text=f'Período {snap["period"]} | revisão {snap["revision"]}',style='Accent.TLabel').pack(anchor='w')
        ttk.Label(panel,text="Abertura = lançamentos anteriores desde zero; não é saldo bancário confirmado.",style='Panel.TLabel',wraplength=700).pack(anchor='w',pady=8)
        table=self.grid(panel,("Conta/moeda","Moeda","Abertura","Entradas","Saídas","Estornos","Movimento","Fechamento"),(140,65,110,110,110,110,110,110))
        keys=("opening_minor","income_minor","expense_minor","reversal_minor","net_minor","closing_minor")
        for a in snap["accounts"]:table.insert("","end",values=(a["account"],a["currency"],*(display(a[k]) for k in keys)))
        for currency,a in snap["currency_totals"].items():table.insert("","end",values=("TOTAL por moeda",currency,*(display(a[k]) for k in keys)))
        ttk.Label(panel,text="Sem conversão de moedas. Recibo: "+snap["sha256"][:18],style='Panel.TLabel').pack(anchor='w',pady=6)
        ttk.Button(panel,text="Fechar",command=win.destroy).pack(anchor='e')
        self.book_balance_window=win;self.book_balance_table=table
        if visible:win.deiconify()
        return snap
    def grid(self,parent,cols,widths,height=8):
        frame=ttk.Frame(parent,style='Panel.TFrame');frame.pack(fill='both',expand=True)
        table=ttk.Treeview(frame,columns=cols,show='headings',height=height);scroll=ttk.Scrollbar(frame,orient='vertical',command=table.yview);table.configure(yscrollcommand=scroll.set)
        for c,w in zip(cols,widths):table.heading(c,text=c);table.column(c,width=w,minwidth=55,stretch=True)
        table.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y');return table
    def ask(self,title,fields):
        win=tk.Toplevel(self.root);win.title(title);win.configure(bg=BG);win.transient(self.root);win.grab_set();values={};out={}
        for i,(key,label,default) in enumerate(fields):
            ttk.Label(win,text=label).grid(row=i,column=0,padx=12,pady=7,sticky='w')
            v=tk.StringVar(value=default);values[key]=v;ttk.Entry(win,textvariable=v,width=32).grid(row=i,column=1,padx=12,pady=7)
        def finish():
            out.update({k:v.get() for k,v in values.items()});win.destroy()
        ttk.Button(win,text='Confirmar',style='Primary.TButton',command=finish).grid(row=len(fields),column=1,padx=12,pady=12,sticky='e')
        win.wait_window();return out or None
    def new_account(self):
        x=self.ask('Nova conta',[('id','ID',''),('name','Nome',''),('currency','Moeda BRL / USD / EUR','BRL')])
        if x:self.ledger.add_account(x['id'],x['name'],x['currency']);self.status.set('Conta registrada');self.show(1)
    def new_rule(self):
        x=self.ask('Nova versão de regra',[('id','ID',''),('query','Descrição contém',''),('category','Categoria',''),('priority','Prioridade 0–100','20'),('from','Vigência início',date.today().isoformat()),('to','Vigência fim opcional',''),('source','Fonte','manual')])
        if x:self.ledger.add_rule(x['id'],x['query'],x['category'],int(x['priority']),x['from'],x['to'] or None,x['source']);self.status.set('Nova versão preservada');self.show(1)
    def new_entry(self):
        accounts=self.ledger.accounts()
        if not accounts: raise LedgerError('Cadastre uma conta em Regras & contas')
        a=accounts[0];x=self.ask('Nova linha manual',[('account','ID da conta',a['id']),('currency','Moeda',a['currency']),('day','Data',self.month.get()+'-01'),('description','Descrição',''),('amount','Valor (positivo)','0.00'),('kind','income ou expense','expense'),('category','Categoria manual opcional','')])
        if x:
            if not x['category']:x.pop('category')
            self.ledger.add_manual(x);self.status.set('Lançamento registrado');self.show(0)
    def selected(self):
        item=self.table.selection()
        if len(item)!=1: raise LedgerError('Selecione exatamente uma linha')
        return item[0]
    def review(self):
        item=self.selected();rev=self.ledger.revision();x=self.ask('Revisar sem sobrescrever',[('mode','manual ou recalcular','manual'),('category','Categoria manual',''),('reason','Motivo','revisão manual')])
        if x:
            if x['mode'] not in ('manual','recalcular'):raise LedgerError('Modo inválido')
            self.ledger.review(item,x['category'],x['reason'],rev,recalculate=x['mode']=='recalcular');self.status.set('Revisão anexada ao histórico');self.show(0)
    def reverse(self):
        item=self.selected();rev=self.ledger.revision();x=self.ask('Estorno (novo lançamento)',[('day','Data do estorno',self.month.get()+'-01'),('reason','Motivo','')])
        if x and messagebox.askyesno('Confirmar estorno','Criar contra-lançamento sem alterar o original?',parent=self.root):
            self.ledger.reverse(item,x['day'],x['reason'],rev);self.status.set('Estorno registrado');self.show(0)
    def cycle_filter(self):
        options=[None,'expense','income','reversal'];self.filter=options[(options.index(self.filter)+1)%len(options)];self.status.set('Filtro: '+str(self.filter or 'todos'));self.show(0)
    def import_file(self):
        path=filedialog.askopenfilename(parent=self.root,filetypes=[('JSON/XLSX','*.json *.xlsx')])
        if not path:return
        rows,h=parse_import(path);preview=self.ledger.preview(rows,h)
        win=tk.Toplevel(self.root);win.title('Prévia de importação');win.geometry('850x450');win.transient(self.root);win.grab_set()
        table=self.grid(win,('Estado','Data','Conta','Moeda','Centavos','Categoria'),(85,85,120,65,90,100))
        for row in preview['items']:
            r=row['event'];table.insert('','end',values=(row['status'],r['day'],r['account'],r['currency'],r['amount_minor'],r['category']))
        def commit():
            receipt=self.ledger.commit(preview);win.destroy();self.status.set(f"Inseridos: {receipt['inserted']}; repetidos: {receipt['duplicates']}");self.show(0)
        self.button(win,'Confirmar lote',commit,True).pack(pady=10)
    def reconcile_report(self):
        if not self.demo:raise LedgerError('Conferência educativa: somente fixture fictícia')
        if not messagebox.askyesno('Conferência educativa','Confirme que o relatório contém somente registros fictícios e nenhum dado financeiro pessoal.',parent=self.root):return
        path=filedialog.askopenfilename(title='Relatório fictício',filetypes=[('Relatório JSON/XLSX','*.json *.xlsx')])
        if not path:return
        try:
            r=read_report(path);self.status.set(f"Conferência local: {len(r['rows'])} registros; estrutura e células conciliadas. Nenhum movimento importado.")
        except (LedgerError,OSError,ValueError):
            self.status.set('Relatório recusado: estrutura ou células divergentes. Nenhum movimento importado.')
    def export(self,ext):
        if self.export_data is None or self.export_data['period']!=self.month.get():raise LedgerError('Atualize a prévia')
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension=ext,filetypes=[(ext.upper(),'*'+ext)],initialfile='financeiro-'+self.month.get()+ext)
        if path:self.status.set('Exportado SHA '+write_report(self.export_data,path))
    def evidence(self):
        r=next(x for x in self.ledger.entries() if x['id']==self.selected());messagebox.showinfo('Proveniência',json.dumps(r,ensure_ascii=False,indent=2),parent=self.root)
def launch(path,demo=False):
    ledger=Ledger(path)
    if demo:seed_demo(ledger)
    root=tk.Tk();app=App(root,ledger,demo);root.mainloop()
