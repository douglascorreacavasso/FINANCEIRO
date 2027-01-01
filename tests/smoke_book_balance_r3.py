import tempfile,tkinter as tk
from pathlib import Path
from financeiro.ledger import Ledger
from financeiro.ui import App,seed_demo
root=tk.Tk();root.withdraw()
try:
    with tempfile.TemporaryDirectory() as d:
        l=Ledger(Path(d)/"fixture.db");seed_demo(l);w=App(root,l,True);rev=l.revision()
        s=w.book_balance(False)
        assert l.verify_book_balance(s) and l.revision()==rev
        rows=[w.book_balance_table.item(i)["values"] for i in w.book_balance_table.get_children()]
        assert len(rows)==4 and sum(x[0]=="TOTAL por moeda" for x in rows)==2
        assert all(x[1] in ("BRL","USD") for x in rows)
        w.book_balance_window.destroy()
    print("GUI 4/4: consulta nativa, totais isolados, revisão imutável e recibo reproduzido")
finally:root.destroy()
