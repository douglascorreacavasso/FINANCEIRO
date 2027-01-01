import tempfile,tkinter as tk,json,sys
from pathlib import Path
from openpyxl import load_workbook
from financeiro.ledger import Ledger
from financeiro.files import write_report,read_report
from financeiro.ui import App,seed_demo
from tkinter import filedialog,messagebox
checks=[]
with tempfile.TemporaryDirectory(prefix='financeiro-ui-fixture-') as d:
    p=Path(d);root=tk.Tk();root.withdraw();ledger=Ledger(p/'fixture.sqlite3');seed_demo(ledger);app=App(root,ledger,True);root.update_idletasks()
    before=ledger.export_preview('2026-12');revision=ledger.revision();source=p/'report.xlsx';write_report(before,source)
    app.tabs[2].invoke();root.update_idletasks();assert app.current==2
    filedialog.askopenfilename=lambda **kw:str(source)
    messagebox.askyesno=lambda *a,**kw:True
    app.reconcile_report();assert 'conciliadas' in app.status.get() and ledger.revision()==revision
    checks.append('native P01 read-only report reconciliation')
    wb=load_workbook(source);wb['Resumo']['E2']=0;wb.save(source);wb.close()
    app.reconcile_report();assert 'recusado' in app.status.get() and ledger.export_preview('2026-12')==before
    checks.append('visible tamper refused; original demo rows/revision untouched')
    app.arena_button.invoke();root.update_idletasks();assert app.current==3;checks.append('ARENA native preserved')
    app.impostos_button.invoke();root.update_idletasks();assert app.current==4 and app.impostos_view.result['status']=='indeterminado' and app.impostos_view.result['submission'] is False;checks.append('P02 review-only preserved')
    root.destroy()
print(json.dumps({'checks':checks,'real_ledger_accessed':False,'hidden_native_ui':True,'external_actions':False},ensure_ascii=False))
