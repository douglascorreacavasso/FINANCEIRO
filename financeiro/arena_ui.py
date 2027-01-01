"""Tk view of ARENA, no references to user ledger or accounts."""
import tkinter as tk
from tkinter import ttk
from .arena import AGENTS,SCENARIOS,evaluate,ArenaError
LABELS={'equilibrado':'Equilibrado','reserva':'Reserva','prioridade':'Prioridade'}
SC_LABEL={'rotina':'Rotina fictícia','pico':'Picos de tarefas','revisao':'Revisão de registros'}
class ArenaView:
    def __init__(self,body):
        self.body=body;self.receipt=None
        style=ttk.Style(body)
        style.configure('Arena.TCombobox',fieldbackground='#0b1924',foreground='#e1f2f6',background='#122b37',arrowcolor='#10cdb0')
        style.map('Arena.TCombobox',fieldbackground=[('readonly','#0b1924')],foreground=[('readonly','#e1f2f6')],selectbackground=[('readonly','#0b1924')],selectforeground=[('readonly','#e1f2f6')])
        style.configure('Arena.TCheckbutton',background='#122b37',foreground='#e1f2f6',indicatorbackground='#0b1924',indicatorforeground='#10cdb0')
        style.map('Arena.TCheckbutton',background=[('active','#345463')],foreground=[('active','#e1f2f6')],indicatorbackground=[('selected','#10cdb0'),('!selected','#0b1924')])
        body.columnconfigure(0,weight=0,minsize=225);body.columnconfigure(1,weight=1);body.columnconfigure(2,weight=0,minsize=215);body.rowconfigure(0,weight=1)
        left=ttk.Frame(body,style='Panel.TFrame',padding=12);left.grid(row=0,column=0,sticky='nsew',padx=(0,12))
        mid=ttk.Frame(body,style='Panel.TFrame',padding=14);mid.grid(row=0,column=1,sticky='nsew',padx=(0,12))
        right=ttk.Frame(body,style='Panel.TFrame',padding=12);right.grid(row=0,column=2,sticky='nsew')
        def title(p,t):ttk.Label(p,text=t,style='Accent.TLabel').pack(anchor='w',pady=(0,12))
        def label(p,t,**kw):ttk.Label(p,text=t,style='Panel.TLabel',**kw).pack(anchor='w',pady=4)
        title(left,'CENÁRIO DIDÁTICO');title(mid,'COMPARAÇÃO — MESMAS CONDIÇÕES');title(right,'ESTADO / PROVA')
        self.scenario=tk.StringVar(value=SC_LABEL['revisao']);self.budget=tk.StringVar(value='40');self.cutoff=tk.StringVar(value='8')
        label(left,'Cenário sintético')
        ttk.Combobox(left,textvariable=self.scenario,values=tuple(SC_LABEL.values()),state='readonly',width=20,style='Arena.TCombobox').pack(fill='x')
        label(left,'Créditos didáticos (pontos)')
        ttk.Entry(left,textvariable=self.budget,width=12).pack(fill='x')
        label(left,'Corte retrospectivo (etapa)')
        ttk.Entry(left,textvariable=self.cutoff,width=12).pack(fill='x')
        label(left,'Agentes com regras fixas')
        self.selected={x:tk.BooleanVar(value=True) for x in AGENTS}
        for x in AGENTS:ttk.Checkbutton(left,text=LABELS[x],variable=self.selected[x],style='Arena.TCheckbutton').pack(anchor='w',pady=3)
        self.run_button=ttk.Button(left,text='Comparar retrospectiva',command=self.run,style='Primary.TButton');self.run_button.pack(fill='x',pady=(10,4))
        label(left,'Sem dinheiro, prêmio, previsão ou operação externa.',wraplength=190)
        cols=('Agente','Tarefas','Usados','Restam','Não atendidos')
        self.table=ttk.Treeview(mid,columns=cols,show='headings',height=4)
        for c,w in zip(cols,(112,90,75,75,110)):
            self.table.heading(c,text=c);self.table.column(c,width=w,minwidth=55,stretch=True)
        self.table.pack(fill='x',pady=6)
        label(mid,'Regras fixas sobre a mesma retrospectiva. Metricas descritivas, sem recomendacao.',wraplength=530)
        label(mid,'Eventos no corte (etapa / versão / disponibilidade / demanda)')
        c2=('Etapa','Versão','Disponível','Demanda')
        event_frame=ttk.Frame(mid,style='Panel.TFrame');event_frame.pack(fill='both',expand=True,pady=4)
        self.events=ttk.Treeview(event_frame,columns=c2,show='headings',height=4)
        scroll=ttk.Scrollbar(event_frame,orient='vertical',command=self.events.yview);self.events.configure(yscrollcommand=scroll.set)
        for c,w in zip(c2,(100,100,125,100)):self.events.heading(c,text=c);self.events.column(c,width=w,minwidth=60,stretch=True)
        self.events.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        self.status=tk.StringVar(value='Pronto');self.proof=tk.StringVar(value='')
        ttk.Label(right,textvariable=self.status,style='Panel.TLabel',wraplength=190).pack(anchor='w',pady=4)
        label(right,'Condições congeladas')
        ttk.Label(right,textvariable=self.proof,style='Panel.TLabel',wraplength=190).pack(anchor='w',pady=4)
        label(right,'Prova: integridade do cenário, não previsão nem aconselhamento.',wraplength=190)
        label(right,'Dados fictícios em memória. Sem ler o livro-caixa, importar, exportar ordens ou conectar contas.',wraplength=190)
        self.run()
    def run(self):
        try:
            scenario=next(k for k,v in SC_LABEL.items() if v==self.scenario.get())
            if not self.budget.get().isascii() or not self.budget.get().isdigit() or not self.cutoff.get().isascii() or not self.cutoff.get().isdigit():raise ArenaError('Informe inteiros no orçamento e corte')
            r=evaluate(scenario,int(self.cutoff.get()),int(self.budget.get()),[x for x,v in self.selected.items() if v.get()])
        except (ArenaError,StopIteration,ValueError) as exc:
            self.status.set('Revisão necessária: '+str(exc));return False
        self.receipt=r
        for t in (self.table,self.events):t.delete(*t.get_children())
        for x in r['results']:
            self.table.insert('','end',values=(LABELS[x['agent']],f"{x['completed']}/{x['rounds']}",x['used'],x['remaining'],x['unmet']))
        for x in r['conditions']['events']:
            self.events.insert('','end',values=(x['step'],x['version'],x['available'],x['demand']))
        self.status.set(f"{len(r['results'])} agentes; {len(r['conditions']['events'])} eventos. Estado sintético calculado.")
        self.proof.set('SHA-256\n'+r['conditions_sha256'])
        return True

