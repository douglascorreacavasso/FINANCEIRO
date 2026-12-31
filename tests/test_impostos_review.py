import tempfile,unittest,copy,json
from pathlib import Path
from financeiro.ledger import Ledger,sha
from financeiro.impostos_review import *
class Review(unittest.TestCase):
 def bad(self,x,code=None):
  with self.assertRaises(ReviewError) as cm:inspect(x)
  if code:self.assertEqual(str(cm.exception),code)
  self.assertNotIn("SECRET-FIXTURE",str(cm.exception))
 def test_empty_native_export_exact(self):
  with tempfile.TemporaryDirectory() as t:
   ledger=Ledger(Path(t)/"empty-fixture.sqlite");v=ledger.export_preview("2029-12")
   self.assertEqual(v,empty_preview("2029-12"));self.assertEqual(native_empty_receipt(v,2029)["rows"],0)
 def test_complete_still_indeterminate(self):
  x=inspect(fixture());self.assertEqual(x["structural_status"],"fixture_structure_consistent");self.assertEqual(x["status"],"indeterminado");self.assertFalse(x["official_rule_verified"]);self.assertFalse(x["submission"]);self.assertFalse(x["legal_calculation"]);self.assertFalse(x["obligation_determined"]);self.assertFalse(x["exemption_determined"])
 def test_missing(self):
  x=inspect(fixture("missing"));self.assertEqual(x["structural_status"],"requires_review");self.assertIn("export_vazio_fixture_ausente",x["missing"]);self.assertIn("documento_ausente:fixture-doc-b",x["missing"])
 def test_conflict_overlap(self):
  x=inspect(fixture("conflict"));self.assertEqual(len(x["rule_conflicts"]),1);self.assertEqual(x["status"],"indeterminado")
 def test_future_publication_unavailable(self):
  x=inspect(fixture("future"));self.assertFalse(x["rule_review"][0]["available_at_cutoff"]);self.assertIn("regra_fixture_indisponivel_no_corte:document_review",x["missing"])
 def test_year_boundary_wrong(self):
  x=fixture();x["facts"][0]["day"]="2030-01-01";self.bad(x,"fato_fora_do_ano_base")
 def test_year_exercise(self):
  x=fixture();x["exercise"]=2029;self.bad(x,"convencao_ficticia_ano_exercicio_invalida")
 def test_year_export(self):
  x=fixture();x["exports"]=[empty_preview("2030-01")];self.bad(x,"export_fora_do_ano_base")
 def test_duplicate_document(self):
  x=fixture();x["documents"].append({**x["documents"][0],"id":"fixture-duplicate"});self.bad(x,"documento_origem_duplicada")
 def test_duplicate_fact_different_id(self):
  x=fixture();x["facts"].append({**x["facts"][0],"id":"fixture-duplicate"});self.bad(x,"fato_documental_duplicado")
 def test_duplicate_export(self):
  x=fixture();x["exports"].append(copy.deepcopy(x["exports"][0]));self.bad(x,"export_origem_duplicada")
 def test_cross_source_duplicate(self):
  x=fixture();x["documents"][0]["source_sha256"]=x["exports"][0]["sha256"];x["facts"][0]["source_sha256"]=x["exports"][0]["sha256"];self.bad(x,"origem_duplicada_entre_documento_export")
 def test_tampered_export(self):
  x=fixture();x["exports"][0]["sha256"]="0"*64;self.bad(x,"export_sha_divergente")
 def test_any_ledger_values_denied_even_valid_hash(self):
  x=fixture();q=x["exports"][0];q["rows"]=[{"amount_minor":123,"description":"SECRET-FIXTURE"}];q["sha256"]=sha({k:v for k,v in q.items() if k!="sha256"});self.bad(x,"somente_export_vazio_fixture_sem_valores")
 def test_unreviewed_document_not_reviewed_fact(self):
  x=fixture();x["documents"][0]["review"]="pending";self.bad(x,"fato_sem_revisao_documental")
 def test_fact_origin_mismatch(self):
  x=fixture();x["facts"][0]["source_sha256"]="a"*64;self.bad(x,"fato_origem_divergente_ou_ausente")
 def test_no_real_rule_or_url(self):
  x=fixture();x["rules"][0]["official_source_url"]="https://example.invalid/legal";self.bad(x,"regra_nao_e_fixture_ou_verificacao_nao_autorizada")
 def test_no_official_verified_claim(self):
  x=fixture();x["rules"][0]["review_status"]="official_verified";self.bad(x,"regra_nao_e_fixture_ou_verificacao_nao_autorizada")
 def test_duplicate_version(self):
  x=fixture();x["rules"].append(copy.deepcopy(x["rules"][0]));self.bad(x,"versao_duplicada")
 def test_skipped_version(self):
  x=fixture();x["rules"][0]["version"]=2;self.bad(x,"lacuna_versao")
 def test_later_version_overlap(self):
  x=fixture();x["rules"].append({**x["rules"][0],"version":2,"available_at":"2030-03-01"});self.assertEqual(len(inspect(x)["rule_conflicts"]),1)
 def test_no_secret_unknown_fields(self):
  for k in ("cpf","password","amount","tax_rate","account","url"):
   x=fixture();x["facts"][0][k]="SECRET-FIXTURE";self.bad(x,"campos_ausentes_ou_nao_autorizados")
 def test_no_bool_year(self):
  x=fixture();x["year_base"]=True;self.bad(x)
 def test_report_receipt_and_exclusive(self):
  x=fixture()
  with tempfile.TemporaryDirectory() as t:
   p=Path(t).resolve()/"review.json";out=export_review(x,p);self.assertEqual(json.loads(p.read_text(encoding="utf8")),out);self.assertEqual(out["receipt_sha256"],sha({k:v for k,v in out.items() if k!="receipt_sha256"}))
   with self.assertRaises(FileExistsError):export_review(x,p)
if __name__=="__main__":unittest.main(verbosity=2)
