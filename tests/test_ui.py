import tempfile,unittest
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from financeiro.ledger import Ledger
from financeiro.ui import App,seed_demo
class Desktop(unittest.TestCase):
    def test_three_views_withdrawn(self):
        try:root=tk.Tk()
        except tk.TclError as e:self.skipTest(str(e))
        root.withdraw()
        with tempfile.TemporaryDirectory() as d:
            db=Ledger(Path(d)/'fixture.sqlite3');seed_demo(db);app=App(root,db,True)
            try:
                root.update_idletasks(); self.assertEqual(root.state(),'withdrawn')
                self.assertEqual(len(app.table.get_children()),5)
                app.tabs[1].invoke();root.update_idletasks();self.assertEqual(app.current,1)
                self.assertEqual(app.title.cget('text'),'Regras & contas')
                app.tabs[2].invoke();root.update_idletasks();self.assertEqual(app.current,2)
                self.assertEqual(len(app.table.get_children()),5)
                self.assertEqual(app.export_data['summary']['BRL']['balance_minor'],424665)
                self.assertEqual(app.export_data['summary']['USD']['balance_minor'],2000)
                app.tabs[0].invoke();root.update_idletasks()
                self.assertEqual(app.current,0); self.assertEqual(root.state(),'withdrawn')
                self.assertTrue(db.verify_chain())
            finally:root.destroy()
if __name__=='__main__':unittest.main()
