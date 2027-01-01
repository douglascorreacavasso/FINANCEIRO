import unittest,tempfile,copy,json,zipfile,io
from pathlib import Path
from openpyxl import load_workbook
from financeiro.ledger import Ledger,sha,LedgerError
from financeiro.files import write_report,read_report
from financeiro.report_verify import verify_snapshot,excel_value
class Reconcile(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory(prefix='financeiro-reconcile-fixture-');self.p=Path(self.tmp.name)
    self.l=Ledger(self.p/'ficticio.sqlite3');self.l.add_account('fixture','Conta fictícia','BRL');self.l.add_account('fixture-usd','Conta fictícia USD','USD')
    self.l.add_manual(dict(account='fixture',currency='BRL',day='2026-12-01',description='Receita fictícia',amount='100.01',kind='income'),'1')
    self.l.add_manual(dict(account='fixture',currency='BRL',day='2026-12-02',description='Compra fictícia',amount='12.34',kind='expense'),'2')
    self.l.add_manual(dict(account='fixture-usd',currency='USD',day='2026-12-03',description='Crédito fictício',amount='3.21',kind='income'),'3')
    self.l.review(self.l.entries()[1]['id'],'didático','Revisão fictícia')
    self.preview=self.l.export_preview('2026-12')
 def tearDown(self):self.tmp.cleanup()
 def xlsx(self):p=self.p/'report.xlsx';write_report(self.preview,p);return p
 def mutate(self,sheet,cell,value):
    p=self.xlsx();w=load_workbook(p);w[sheet][cell]=value;w.save(p);w.close();return p
 def reseal(self,o):o['sha256']=sha({k:v for k,v in o.items() if k!='sha256'});return o
 def test_valid_fixture_multiple_currencies(self):
    p=self.xlsx();self.assertEqual(read_report(p),self.preview);self.assertEqual(self.preview['summary']['BRL']['balance_minor'],8767);self.assertEqual(self.preview['summary']['USD']['balance_minor'],321)
 def test_visible_history_tamper(self):
    p=self.mutate('Histórico','F2',999)
    with self.assertRaises(LedgerError):read_report(p)
 def test_visible_summary_tamper(self):
    p=self.mutate('Resumo','E2',0)
    with self.assertRaises(LedgerError):read_report(p)
 def test_formula_in_visible_snapshot(self):
    p=self.mutate('Resumo','E2','=1+1')
    with self.assertRaises(LedgerError):read_report(p)
 def test_metadata_tamper(self):
    p=self.mutate('Proveniência','B2','2026-11')
    with self.assertRaises(LedgerError):read_report(p)
 def test_hidden_row_refused(self):
    p=self.xlsx();w=load_workbook(p);w['Histórico'].row_dimensions[2].hidden=True;w.save(p);w.close()
    with self.assertRaises(LedgerError):read_report(p)
 def test_display_number_format_refused(self):
    p=self.xlsx();w=load_workbook(p);w['Resumo']['E2'].number_format='0.0';w.save(p);w.close()
    with self.assertRaises(LedgerError):read_report(p)
 def test_wrong_type_fail_closed(self):
    n=copy.deepcopy(self.preview);n['reviews'][0]['entry_id']=[];self.reseal(n)
    with self.assertRaises(LedgerError):verify_snapshot(n)
 def test_extra_sheet(self):
    p=self.xlsx();w=load_workbook(p);w.create_sheet('Extra');w.save(p);w.close()
    with self.assertRaises(LedgerError):read_report(p)
 def test_extra_hidden_dimension_cell(self):
    p=self.xlsx();r=p.read_bytes();buffers=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(r)) as old,zipfile.ZipFile(buffers,'w',compression=zipfile.ZIP_DEFLATED) as new:
     for n in old.namelist():
      b=old.read(n)
      if n=='xl/worksheets/sheet1.xml':
       b=b.replace(b'</sheetData>',b'<row r="25"><c r="A25" t="inlineStr"><is><t>extra</t></is></c></row></sheetData>')
      new.writestr(n,b)
    p.write_bytes(buffers.getvalue())
    with self.assertRaises(LedgerError):read_report(p)
 def test_resealed_summary_refused(self):
    n=copy.deepcopy(self.preview);n['summary']['BRL']['balance_minor']=0;self.reseal(n)
    with self.assertRaises(LedgerError):verify_snapshot(n)
 def test_resealed_effective_review_refused(self):
    n=copy.deepcopy(self.preview);n['rows'][1]['effective_category']='Outro';self.reseal(n)
    with self.assertRaises(LedgerError):verify_snapshot(n)
 def test_resealed_amount_without_event_hash_refused(self):
    n=copy.deepcopy(self.preview);n['rows'][0]['amount_minor']=1;self.reseal(n)
    with self.assertRaises(LedgerError):verify_snapshot(n)
 def test_fiscal_bridge_not_extended(self):
    n=copy.deepcopy(self.preview);n['bridge']['legal_rules']=['fictitious'];self.reseal(n)
    with self.assertRaises(LedgerError):verify_snapshot(n)
 def test_empty_snapshot(self):
    p=self.p/'empty.xlsx';v=self.l.export_preview('2026-11');write_report(v,p);self.assertEqual(read_report(p),v)
 def test_cross_month_reversal_scope_partial(self):
    self.l.reverse(self.preview['rows'][0]['id'],'2027-01-02','Estorno fictício');v=self.l.export_preview('2027-01');p=self.p/'rev.xlsx';write_report(v,p);self.assertEqual(read_report(p),v)
 def test_excel_safe_integer_boundary(self):
    self.assertEqual(excel_value(999999999999999),999999999999999);self.assertEqual(excel_value(1000000000000000),'1000000000000000')
    rows=[dict(record_id=str(i),account='fixture',currency='BRL',day='2026-11-01',description='Valor limite fictício',amount='10000000000',kind='income') for i in range(1000)]
    self.l.commit(self.l.preview(rows,sha('fixture-limit')));v=self.l.export_preview('2026-11');p=self.p/'large.xlsx';write_report(v,p);self.assertEqual(read_report(p),v)
    wb=load_workbook(p,read_only=True);self.assertEqual(wb['Resumo']['E2'].value,'1000000000000000');wb.close()
 def test_duplicate_json(self):
    p=self.p/'bad.json';p.write_text('{"schema":"financeiro.export.v1","schema":"financeiro.export.v1"}',encoding='utf8')
    with self.assertRaises(LedgerError):read_report(p)
if __name__=='__main__':unittest.main()
