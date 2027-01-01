import tempfile,unittest,copy,sqlite3,random
from pathlib import Path
from contextlib import closing
from financeiro.ledger import Ledger,LedgerError,sha
class BalanceR3(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.path=Path(self.t.name)/"fixture.sqlite";self.l=Ledger(self.path)
        for id,c in (("a","BRL"),("b","BRL"),("u","USD"),("z","EUR")):self.l.add_account(id,"Fixture "+id,c)
        self.n=0
    def tearDown(self):self.t.cleanup()
    def post(self,day,amount,kind="income",account="a",currency="BRL"):
        self.n+=1;self.l.add_manual(dict(account=account,currency=currency,day=day,description="Fixture sintética",amount=amount,kind=kind),str(self.n))
        return self.l.entries()[next(i for i,r in enumerate(self.l.entries()) if r["source_sha"]==sha(["manual",str(self.n)]))]["id"]
    def test_opening_movement_closing(self):
        self.post("2026-11-01","20");e=self.post("2026-11-02","3","expense")
        self.l.reverse(e,"2026-12-02","fixture");self.post("2026-12-04","2","expense")
        self.post("2027-01-01","100");r=self.l.book_balance_snapshot("2026-12");a=r["accounts"][0]
        self.assertEqual((a["opening_minor"],a["expense_minor"],a["reversal_minor"],a["net_minor"],a["closing_minor"]),(1700,200,300,100,1800))
        self.assertEqual(a["count_in_period"],2);self.assertFalse(r["bank_balance_verified"])
        self.assertEqual(self.l.summary("2026-12")["BRL"]["balance_minor"],100)
    def test_currency_separation_and_zero_accounts(self):
        self.post("2026-12-01","10",account="b");self.post("2026-12-02","2",account="u",currency="USD")
        r=self.l.book_balance_snapshot("2026-12")
        self.assertEqual(r["currency_totals"]["BRL"]["closing_minor"],1000)
        self.assertEqual(r["currency_totals"]["USD"]["closing_minor"],200)
        self.assertEqual(r["currency_totals"]["EUR"]["closing_minor"],0)
        self.assertEqual(len(r["accounts"]),4);self.assertNotIn("total_all_currencies",r)
    def test_read_only_and_stale(self):
        self.post("2026-12-01","1");before=self.path.read_bytes();rev=self.l.revision()
        r=self.l.book_balance_snapshot("2026-12");self.assertTrue(self.l.verify_book_balance(r))
        self.assertEqual(rev,self.l.revision());self.assertEqual(before,self.path.read_bytes())
        self.post("2027-01-01","1");self.assertFalse(self.l.verify_book_balance(r))
    def test_resealed_false_total(self):
        r=self.l.book_balance_snapshot("2026-12");x=copy.deepcopy(r);x["accounts"][0]["closing_minor"]=2;x["sha256"]=sha({k:v for k,v in x.items() if k!="sha256"})
        self.assertFalse(self.l.verify_book_balance(x))
    def test_chain_corruption_blocks(self):
        self.post("2026-12-01","1")
        with closing(sqlite3.connect(self.path)) as db,db:db.execute("DROP TRIGGER no_entry_update");db.execute("UPDATE entries SET amount_minor=99")
        with self.assertRaisesRegex(LedgerError,"divergente"):self.l.book_balance_snapshot("2026-12")
    def test_cents_oracle(self):
        rng=random.Random(7);x0=x1=0
        for i in range(30):
            n=rng.randint(1,1000);kind="expense" if i%3==0 else "income";m=11+i%2
            self.post(f"2026-{m:02}-{i%28+1:02}",f"{n//100}.{n%100:02}",kind)
            signed=-n if kind=="expense" else n
            if m==11:x0+=signed
            else:x1+=signed
        a=self.l.book_balance_snapshot("2026-12")["accounts"][0]
        self.assertEqual((a["opening_minor"],a["net_minor"],a["closing_minor"]),(x0,x1,x0+x1))
if __name__=="__main__":unittest.main()
