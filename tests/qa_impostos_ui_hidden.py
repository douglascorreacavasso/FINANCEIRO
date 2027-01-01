import tempfile,tkinter as tk,json
from pathlib import Path
from financeiro.ledger import Ledger
from financeiro.ui import App
checks=[]
def ck(n,v):assert v,n;checks.append(n)
with tempfile.TemporaryDirectory() as d:
    root=tk.Tk();root.withdraw();ledger=Ledger(Path(d)/'empty.sqlite');app=App(root,ledger,demo=True);root.update_idletasks()
    before=ledger.export_preview('2026-12')
    class NoLedger:
        def __getattr__(self,key):raise AssertionError('P02 must not access ledger')
    app.ledger=NoLedger();app.impostos_button.invoke();root.update_idletasks()
    view=app.impostos_view
    ck('P02 navegação real sem ledger',app.current==4 and view.result['status']=='indeterminado')
    ck('fixture estrutural completa',view.result['structural_status']=='fixture_structure_consistent' and view.result['submission'] is False)
    view.case.set('missing');view.button.invoke();ck('ausentes requerem revisão',view.result['structural_status']=='requires_review')
    view.case.set('conflict');view.button.invoke();ck('conflitos visíveis',len(view.result['rule_conflicts'])==1)
    view.case.set('future');view.button.invoke();ck('futuro indisponível no corte',not view.result['rule_review'][0]['available_at_cutoff'])
    ck('sem cálculo, obrigação, envio',all(view.result[k] is False for k in ('legal_calculation','obligation_determined','official_rule_verified','submission')))
    app.previous.invoke();root.update_idletasks();ck('ARENA preservada',app.current==3 and hasattr(app,'arena_view'))
    app.ledger=ledger;app.next.invoke();root.update_idletasks();ck('retorno planilha e export vazio intacto',app.current==0 and ledger.export_preview('2026-12')==before)
    root.destroy()
print(json.dumps({'passed':len(checks),'checks':checks,'hidden_window':True,'real_ledger_accessed':False},ensure_ascii=True))
