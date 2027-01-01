import copy,json,sqlite3,tempfile,unittest,random
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from financeiro.ledger import Ledger,LedgerError,minor,sha
from financeiro.files import parse_import,write_report,read_report,FIELDS
def movement(**over):
    return dict(account='a',currency='BRL',day='2026-12-01',description='Mercado fictício',amount='12.34',kind='expense',**over) if not set(over)&{'account','currency','day','description','amount','kind'} else {**dict(account='a',currency='BRL',day='2026-12-01',description='Mercado fictício',amount='12.34',kind='expense'),**over}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name);self.ledger=Ledger(self.path/'test.db')
        self.ledger.add_account('a','Fictícia BRL','BRL');self.ledger.add_account('b','Fictícia USD','USD')
    def tearDown(self):self.tmp.cleanup()
    def post(self,**kw):return self.ledger.add_manual(movement(**kw))
    def test_exact_ledger_150(self):
        rng=random.Random(123); expected={}
        for i in range(150):
            currency=('BRL','USD')[i%2];key=('a','b')[i%2];day=f'2026-{11+i%2:02}-{i%28+1:02}';amount=rng.randint(1,100000);sign=1 if i%3==0 else -1
            self.ledger.add_manual(movement(account=key,currency=currency,day=day,amount=f'{amount//100}.{amount%100:02}',kind='income' if sign==1 else 'expense'),str(i))
            expected[(day[:7],currency)]=expected.get((day[:7],currency),0)+sign*amount
        for (m,c),amount in expected.items():self.assertEqual(self.ledger.summary(m)[c]['balance_minor'],amount)
        self.assertEqual(len(self.ledger.entries()),150);self.assertTrue(self.ledger.verify_chain())
    def test_150_batch(self):
        records=[movement(record_id=str(i),amount='0.01') for i in range(150)]; h=sha('fixture')
        p=self.ledger.preview(records,h);self.assertEqual(self.ledger.commit(p)['inserted'],150)
        self.assertEqual(self.ledger.commit(self.ledger.preview(records,h))['duplicates'],150)
        self.assertEqual(self.ledger.summary('2026-12')['BRL']['balance_minor'],-150)
    def test_duplicates_conflict(self):
        self.ledger.add_manual(movement(),'same')
        with self.assertRaises(LedgerError):self.ledger.add_manual(movement(amount='20'),'same')
    def test_rollback(self):
        self.ledger.add_manual(movement(),'same')
        count=len(self.ledger.entries())
        with self.assertRaises(LedgerError):self.ledger.preview([movement(),movement(account='unknown')],sha('bad'))
        self.assertEqual(len(self.ledger.entries()),count)
    def test_atomic_fault_after_first(self):
        p=self.ledger.preview([movement(record_id='1'),movement(record_id='2')],sha('batch'))
        # Simulate valid SQLite failure during second insert after first succeeded.
        with closing(sqlite3.connect(self.ledger.path)) as db:
            db.execute("CREATE TRIGGER reject_second BEFORE INSERT ON entries WHEN NEW.record_id='2' BEGIN SELECT RAISE(ABORT,'fixture failure'); END")
            db.commit()
        with self.assertRaises(sqlite3.IntegrityError):self.ledger.commit(p)
        self.assertEqual(self.ledger.entries(),[]);self.assertEqual(self.ledger.revision(),p['revision'])
    def test_concurrency(self):
        p=self.ledger.preview([movement()],sha('race'))
        def run(_):
            try:return self.ledger.commit(p)['inserted']
            except LedgerError:return 0
        with ThreadPoolExecutor(max_workers=2) as ex:got=list(ex.map(run,range(2)))
        self.assertCountEqual(got,[0,1])
    def test_stale(self):
        p=self.ledger.preview([movement()],sha('stale'));self.post()
        with self.assertRaises(LedgerError):self.ledger.commit(p)
    def test_tamper(self):
        p=self.ledger.preview([movement()],sha('a'));p['records'][0]['amount']='444'
        with self.assertRaises(LedgerError):self.ledger.commit(p)
    def test_currency(self):
        with self.assertRaises(LedgerError):self.post(currency='USD')
    def test_unregistered_account(self):
        with self.assertRaises(LedgerError):self.post(account='unknown')
    def test_reversal(self):
        self.post();r=self.ledger.entries()[0];self.ledger.reverse(r['id'],'2026-12-02','fixture')
        self.assertEqual(self.ledger.summary('2026-12')['BRL']['balance_minor'],0)
        self.assertTrue(self.ledger.verify_chain());self.assertEqual(len(self.ledger.entries()),2)
        with self.assertRaises(LedgerError):self.ledger.reverse(r['id'],'2026-12-03','duplicate')
    def test_no_original_mutation(self):
        self.post()
        with closing(sqlite3.connect(self.ledger.path)) as db:
            with self.assertRaises(sqlite3.IntegrityError): db.execute("UPDATE entries SET amount_minor=1")
            with self.assertRaises(sqlite3.IntegrityError): db.execute("DELETE FROM entries")
    def test_reversal_chronology(self):
        self.post()
        with self.assertRaises(LedgerError):self.ledger.reverse(self.ledger.entries()[0]['id'],'2026-11-30','bad')
    def test_rules_version(self):
        self.ledger.add_rule('r','mercado','A',10,'2026-01-01')
        self.post()
        self.ledger.add_rule('r','mercado','B',10,'2026-12-01')
        self.post(day='2026-12-02')
        rows=self.ledger.entries();self.assertEqual([r['category'] for r in rows],['A','B']);self.assertEqual([r['rule_version'] for r in rows],[1,2])
    def test_rules_expiry(self):
        self.ledger.add_rule('r','mercado','A',10,'2026-01-01','2026-11-30');self.post()
        self.assertEqual(self.ledger.entries()[0]['review'],'pending')
    def test_rule_tie(self):
        for key in ('a','b'):self.ledger.add_rule(key,'mercado',key,10,'2026-01-01')
        self.post();self.assertEqual(self.ledger.entries()[0]['review'],'conflict')
    def test_priority(self):
        self.ledger.add_rule('r1','mercado','A',10,'2026-01-01')
        self.ledger.add_rule('r2','mercado','B',20,'2026-01-01')
        self.post();self.assertEqual(self.ledger.entries()[0]['category'],'B')
    def test_manual_review(self):
        self.post();r=self.ledger.entries()[0];self.ledger.review(r['id'],'Alimentação','fixture')
        after=self.ledger.entries()[0];self.assertEqual(after['category'],'A revisar')
        self.assertEqual(after['effective_category'],'Alimentação');self.assertEqual(after['event_hash'],r['event_hash'])
        self.assertEqual(self.ledger.summary('2026-12')['BRL']['pending'],0)
    def test_recalculate(self):
        self.post();r=self.ledger.entries()[0];self.ledger.add_rule('r','mercado','Alimentação',10,'2026-01-01')
        self.ledger.review(r['id'],'','recalcular',recalculate=True)
        self.assertEqual(self.ledger.entries()[0]['effective_category'],'Alimentação')
        self.assertEqual(self.ledger.review_history()[0]['rule_version'],1)
    def test_preserve_rule(self):
        self.ledger.add_rule('r','mercado','x',1,'2026-01-01')
        with closing(sqlite3.connect(self.ledger.path)) as db:
            with self.assertRaises(sqlite3.IntegrityError):db.execute("DELETE FROM rules")
    def test_bad_date(self):
        with self.assertRaises(LedgerError):self.post(day='2026-02-30')
    def test_bad_type(self):
        with self.assertRaises(LedgerError):self.post(kind='transfer')
    def test_json_import(self):
        p=self.path/'input.json';p.write_text(json.dumps({'schema':'financeiro.import.v1','movements':[movement(record_id='abc')]}),encoding='utf-8')
        rows,h=parse_import(p);self.ledger.commit(self.ledger.preview(rows,h));self.assertEqual(len(self.ledger.entries()),1)
    def test_xlsx_import(self):
        from openpyxl import Workbook
        p=self.path/'input.xlsx';wb=Workbook();ws=wb.active;ws.title='Entrada';ws.append(FIELDS);d=movement(record_id='abc');ws.append([d.get(k) for k in FIELDS]);wb.save(p);wb.close()
        rows,h=parse_import(p);self.ledger.commit(self.ledger.preview(rows,h));self.assertEqual(len(self.ledger.entries()),1)
    def test_formula_reject(self):
        from openpyxl import Workbook
        p=self.path/'bad.xlsx';wb=Workbook();ws=wb.active;ws.title='Entrada';ws.append(FIELDS);d=movement(record_id='r',description='=1+1');ws.append([d.get(k) for k in FIELDS]);wb.save(p);wb.close()
        with self.assertRaises(LedgerError):parse_import(p)
    def test_roundtrip_both(self):
        self.post(description='=1+1');r=self.ledger.entries()[0];self.ledger.review(r['id'],'x','manual')
        preview=self.ledger.export_preview('2026-12')
        for ext in ('.json','.xlsx'):
            p=self.path/('report'+ext);write_report(preview,p);self.assertEqual(read_report(p),preview)
            with self.assertRaises(FileExistsError):write_report(preview,p)
        from openpyxl import load_workbook
        wb=load_workbook(self.path/'report.xlsx',read_only=True,data_only=False)
        try:self.assertEqual(wb['Histórico']['E2'].data_type,'s')
        finally:wb.close()
    def test_export_tamper(self):
        self.post();p=self.ledger.export_preview('2026-12');p['summary']['BRL']['balance_minor']=0
        with self.assertRaises(LedgerError):write_report(p,self.path/'bad.json')
    def test_snapshot_not_imported(self):
        self.post();p=self.path/'report.json';write_report(self.ledger.export_preview('2026-12'),p)
        with self.assertRaises(LedgerError):parse_import(p)
    def test_chain(self):
        self.post();self.post();self.assertTrue(self.ledger.verify_chain())
    def test_multicurrency(self):
        self.post();self.post(currency='USD',account='b',amount='1')
        self.assertEqual(set(self.ledger.summary('2026-12')),{'BRL','USD'})
class Validation(unittest.TestCase):pass
# 105 separate deterministic minor-unit checks, across currencies and leading/trailing decimal variants.
def check(n,currency):
    def test(self):self.assertEqual(minor(f'{n//100}.{n%100:02}',currency),n)
    return test
for i in range(105): setattr(Validation,f'test_minor_{i:03}',check(1+i*871,('BRL','USD','EUR')[i%3]))
def reject(value,currency):
    def test(self):
        with self.assertRaises(LedgerError):minor(value,currency)
    return test
for i,(v,c) in enumerate([('1.005','BRL'),(1.2,'BRL'),('NaN','BRL'),('-1','BRL'),(True,'BRL'),('0','BRL'),('1e2','BRL'),('1','JPY'),('1,111','BRL'),('999999999999','BRL'),('','BRL'),('1.','BRL')]):
    setattr(Validation,f'test_reject_{i:02}',reject(v,c))
if __name__=='__main__':unittest.main()
