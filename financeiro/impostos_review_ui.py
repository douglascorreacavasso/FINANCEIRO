"""P02 synthetic documentary review panel; never receives app.ledger."""
import json,tkinter as tk
from tkinter import ttk,filedialog
from .impostos_review import fixture,inspect,export_review
class ImpostosReviewView:
    def __init__(self,parent):
        self.parent=parent;self.result=None
        box=ttk.Frame(parent,style="Panel.TFrame",padding=14);box.pack(fill="both",expand=True)
        bar=ttk.Frame(box);bar.pack(fill="x")
        ttk.Label(bar,text="IMPOSTOS · revisão estrutural fictícia",style="Accent.TLabel").pack(side="left")
        self.case=tk.StringVar(value="complete")
        ttk.Combobox(bar,textvariable=self.case,values=("complete","missing","conflict","future"),state="readonly",width=14).pack(side="left",padx=12)
        self.button=ttk.Button(bar,text="Revisar exemplo sintético",command=self.refresh);self.button.pack(side="left",padx=8)
        self.export_button=ttk.Button(bar,text="Exportar relatório de revisão",command=self.export);self.export_button.pack(side="left")
        self.status=tk.StringVar(value="")
        ttk.Label(box,textvariable=self.status,wraplength=950).pack(anchor="w",pady=8)
        ttk.Label(box,text="Sem dados reais, taxas, cálculos fiscais, declaração ou envio. Estado fiscal sempre indeterminado.",wraplength=950).pack(anchor="w")
        self.text=tk.Text(box,bg="#122b37",fg="#e1f2f6",font=("Consolas",10),wrap="word",height=18)
        self.text.pack(fill="both",expand=True,pady=8);self.refresh()
    def refresh(self):
        self.result=inspect(fixture(self.case.get()))
        self.status.set("Resultado fiscal: INDETERMINADO | "+self.result["structural_status"])
        self.text.configure(state="normal");self.text.delete("1.0","end");self.text.insert("1.0",json.dumps(self.result,ensure_ascii=False,indent=2));self.text.configure(state="disabled")
    def export(self):
        target=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("Relatório JSON",".json")])
        if not target:return
        try:
            out=export_review(fixture(self.case.get()),target)
            self.status.set("Relatório estrutural exportado; sem declaração. "+out["receipt_sha256"][:12])
        except (OSError,ValueError,TypeError):self.status.set("Exportação recusada; escolha um novo destino local.")
