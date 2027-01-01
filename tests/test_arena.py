import unittest,hashlib,json,itertools
from financeiro.arena import AGENTS,SCENARIOS,Event,ArenaError,fixture,snapshot,evaluate
class ArenaCore(unittest.TestCase):
    def test_oracle(self):
        r=evaluate('rotina',3,10)
        self.assertEqual([(a['used'],a['remaining'],a['completed'],a['unmet']) for a in r['results']],[(10,0,1,7),(5,5,0,12),(10,0,0,7)])
    def test_versions(self):
        a=snapshot(fixture('revisao'),5);b=snapshot(fixture('revisao'),6);c=snapshot(fixture('revisao'),9)
        self.assertEqual((a[1].version,b[1].version,c[3].version),(1,2,2))
        self.assertEqual((a[1].demand,b[1].demand,c[3].demand),(5,12,7))
    def test_no_future_revision(self):
        a=[Event(1,1,1,2,0),Event(1,10,2,30,1)]
        self.assertEqual(snapshot(a,9),tuple(a[:1]))
    def test_invalid_contract(self):
        for args in [(1,0,1,2,0),(1,1,True,2,0),(1,1,1,-1,0),(1,1,1,31,0),(1,1,1,2,2),(1,1,1,2.0,0)]:
            with self.subTest(args=args),self.assertRaises(ArenaError):Event(*args)
        for rows in [[Event(1,1,1,2,0)]*2,[Event(1,2,2,2,0)],[Event(1,2,1,2,0),Event(1,2,2,3,0)],[]]:
            with self.assertRaises(ArenaError):snapshot(rows,2)
    def test_bad_evaluation(self):
        for k in (dict(scenario='unknown'),dict(cutoff=0),dict(cutoff=True),dict(budget=-1),dict(budget=1001),dict(budget=2.5),dict(budget=True),dict(agents=[]),dict(agents=['reserva','reserva']),dict(agents=['real'])):
            with self.subTest(k=k),self.assertRaises(ArenaError):evaluate(**k)
    def test_against_invariants(self):
        count=0
        for scenario,cutoff,budget in itertools.product(SCENARIOS,(1,2,3,4,5,6,7,8,9,12),(1,10,40,1000)):
            r=evaluate(scenario,cutoff,budget)
            exp=snapshot(fixture(scenario),cutoff);needed=sum(x.demand for x in exp)
            self.assertEqual(len(r['results']),3);self.assertFalse(r['external_actions']);self.assertFalse(r['real_money']);self.assertFalse(r['prediction'])
            for a in r['results']:
                self.assertEqual(a['conditions_sha256'],r['conditions_sha256'])
                self.assertEqual(a['used']+a['remaining'],budget)
                self.assertEqual(a['used']+a['unmet'],needed)
                self.assertEqual(a['completed'],sum(x['complete'] for x in a['trace']))
                for t in a['trace']:
                    self.assertLessEqual(t['available'],cutoff);self.assertGreaterEqual(t['remaining'],0);self.assertLessEqual(t['used'],t['demand'])
                self.assertEqual([t['step'] for t in a['trace']],[x.step for x in exp])
            count+=1
        self.assertEqual(count,120)
    def test_determinism_receipt(self):
        a=evaluate('revisao',8,40,['reserva','prioridade']);b=evaluate('revisao',8,40,['reserva','prioridade'])
        self.assertEqual(a,b)
        digest=a.pop('receipt_sha256')
        self.assertEqual(digest,hashlib.sha256(json.dumps(a,sort_keys=True,separators=(',',':')).encode()).hexdigest())
        c=evaluate('revisao',9,40,['reserva','prioridade']);self.assertNotEqual(c['conditions_sha256'],a['conditions_sha256'])
    def test_same_conditions_different_agent_order(self):
        a=evaluate(agents=AGENTS);b=evaluate(agents=AGENTS[::-1])
        self.assertEqual(a['conditions_sha256'],b['conditions_sha256'])
        self.assertEqual({x['agent']:x for x in a['results']},{x['agent']:x for x in b['results']})
    def test_subset(self):
        r=evaluate(agents=['reserva'])
        self.assertEqual([x['agent'] for x in r['results']],['reserva'])
class ArenaNative(unittest.TestCase):
    def test_integrated_without_ledger(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        import tkinter as tk
        from financeiro.ledger import Ledger
        from financeiro.ui import App,seed_demo
        class Never:
            def __getattr__(self,k):raise AssertionError('Arena must not access ledger '+k)
        root=tk.Tk();root.withdraw()
        try:
            with TemporaryDirectory() as d:
                db=Ledger(Path(d)/'fixture.sqlite3');seed_demo(db);app=App(root,db,True)
                before=(db.revision(),db.verify_chain(),db.entries())
                app.ledger=Never();app.arena_button.invoke();root.update_idletasks()
                self.assertEqual(app.current,3);self.assertEqual(root.state(),'withdrawn')
                a=app.arena_view;self.assertEqual(len(a.table.get_children()),3)
                a.cutoff.set('5');a.run_button.invoke();self.assertEqual(len(a.events.get_children()),5)
                old=a.receipt.copy();a.budget.set('-1');a.run_button.invoke();self.assertEqual(a.receipt,old);self.assertIn('Revisão',a.status.get())
                app.ledger=db;app.tabs[0].invoke();self.assertEqual(app.current,0)
                self.assertEqual(before,(db.revision(),db.verify_chain(),db.entries()))
        finally:root.destroy()
if __name__=='__main__':unittest.main()

