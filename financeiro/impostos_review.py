"""P02 structural documentary review, deliberately not a tax calculator."""
from datetime import date
import copy,re,json
from pathlib import Path
from .ledger import sha as native_sha
SCHEMA="financeiro.impostos.review-fixture.v1"
REPORT="financeiro.impostos.review-report.v1"
FIX=re.compile(r"fixture-[a-z0-9-]{1,45}\Z")
H=re.compile(r"[a-f0-9]{64}\Z")
DOC_KINDS={"fixture_declaration","fixture_receipt","fixture_summary"}
FACT_KINDS={"document_presence","reconciliation_marker","review_marker"}
CRITERIA={"document_review","reconciliation_review"}
STATUSES={"pending","reviewed_fixture"}
class ReviewError(ValueError):pass
def require(v,code):
    if not v:raise ReviewError(code)
def exact(x,keys):require(type(x) is dict and set(x)==set(keys),"campos_ausentes_ou_nao_autorizados")
def ident(x):return type(x) is str and bool(FIX.fullmatch(x))
def hashok(x):return type(x) is str and bool(H.fullmatch(x))
def enum(x,opts):return type(x) is str and x in opts
def integer(x,lo,hi):return type(x) is int and lo<=x<=hi
def day(x):
    require(type(x) is str and bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}",x)),"data_invalida")
    try:return date.fromisoformat(x)
    except ValueError:raise ReviewError("data_invalida") from None
def period(x):
    require(type(x) is str and bool(re.fullmatch(r"\d{4}-\d{2}",x)),"periodo_invalido")
    return day(x+"-01")
def uniq(seq,code):
    require(len(seq)==len(set(seq)),code)
def empty_preview(month):
    # Exact native export shape for an EMPTY synthetic ledger (no accounts/amounts).
    period(month)
    obj={"schema":"financeiro.export.v1","period":month,"revision":0,"rows":[],"summary":{},"historical":True,"reviews":[],"bridge":{"impostos":"review-only","legal_rules":[]}}
    return {**obj,"sha256":native_sha(obj)}
def native_empty_receipt(obj,year_base):
    exact(obj,("schema","period","revision","rows","summary","historical","reviews","bridge","sha256"))
    # Reject any raw ledger contents, even if its digest is otherwise valid.
    require(obj["schema"]=="financeiro.export.v1" and obj["historical"] is True and obj["rows"]==[] and obj["summary"]=={} and obj["reviews"]==[] and obj["bridge"]=={"impostos":"review-only","legal_rules":[]} and integer(obj["revision"],0,0),"somente_export_vazio_fixture_sem_valores")
    require(period(obj["period"]).year==year_base,"export_fora_do_ano_base")
    require(hashok(obj["sha256"]) and native_sha({k:v for k,v in obj.items() if k!="sha256"})==obj["sha256"],"export_sha_divergente")
    return {"period":obj["period"],"revision":obj["revision"],"source_sha256":obj["sha256"],"rows":0,"scope":"empty_synthetic_native_export"}
def fixture(case="complete"):
    # Dates below define a fictional convention, NOT a legal exercise/year relationship.
    source_a=native_sha({"fixture":"document presence only"})
    source_b=native_sha({"fixture":"empty reconciliation marker"})
    src_rule=native_sha({"fixture":"versioned documentary review; no legal content"})
    e=2030;y=2029
    x={"schema":SCHEMA,"scope":"synthetic_structural_review_only","year_base":y,"exercise":e,"as_of":"2030-06-01",
       "documents":[{"id":"fixture-doc-a","kind":"fixture_receipt","year_base":y,"source_sha256":source_a,"present":True,"review":"reviewed_fixture"},
                    {"id":"fixture-doc-b","kind":"fixture_summary","year_base":y,"source_sha256":source_b,"present":True,"review":"reviewed_fixture"}],
       "facts":[{"id":"fixture-fact-a","document_id":"fixture-doc-a","kind":"document_presence","day":"2029-01-01","source_sha256":source_a,"review":"reviewed_fixture"},
                {"id":"fixture-fact-b","document_id":"fixture-doc-b","kind":"reconciliation_marker","day":"2029-12-31","source_sha256":source_b,"review":"reviewed_fixture"}],
       "exports":[empty_preview("2029-12")],
       "rules":[{"id":"fixture-rule-a","version":1,"criterion":"document_review","required_doc_kind":"fixture_receipt","exercise":e,"valid_from":"2030-01-01","valid_to":"2030-12-31","available_at":"2030-01-02","source_kind":"synthetic_placeholder","source_sha256":src_rule,"official_source_url":None,"verified_at":None,"review_status":"unverified","decision":"requires_human_review"},
                {"id":"fixture-rule-b","version":1,"criterion":"reconciliation_review","required_doc_kind":"fixture_summary","exercise":e,"valid_from":"2030-01-01","valid_to":"2030-12-31","available_at":"2030-01-02","source_kind":"synthetic_placeholder","source_sha256":src_rule,"official_source_url":None,"verified_at":None,"review_status":"unverified","decision":"requires_human_review"}]}
    if case=="missing":
        x["documents"][1]["present"]=False;x["documents"][1]["review"]="pending";x["facts"].pop();x["exports"]=[]
    elif case=="conflict":
        x["rules"].append({**x["rules"][0],"id":"fixture-rule-c","required_doc_kind":"fixture_declaration"})
    elif case=="future":
        x["rules"][0]["available_at"]="2030-07-01"
    elif case!="complete":raise ReviewError("fixture_desconhecida")
    return x
def _validate(x):
    exact(x,("schema","scope","year_base","exercise","as_of","documents","facts","exports","rules"))
    require(x["schema"]==SCHEMA and x["scope"]=="synthetic_structural_review_only","escopo_nao_autorizado")
    y,e=x["year_base"],x["exercise"]
    require(integer(y,2000,2099) and integer(e,2001,2100) and e==y+1,"convencao_ficticia_ano_exercicio_invalida")
    at=day(x["as_of"]);require(at.year==e,"corte_fora_exercicio_ficticio")
    for k,limit in (("documents",100),("facts",200),("exports",12),("rules",100)):
        require(type(x[k]) is list and len(x[k])<=limit,"colecao_invalida")
    docs={}
    for d in x["documents"]:
        exact(d,("id","kind","year_base","source_sha256","present","review"))
        require(ident(d["id"]) and enum(d["kind"],DOC_KINDS) and integer(d["year_base"],y,y) and hashok(d["source_sha256"]) and type(d["present"]) is bool and enum(d["review"],STATUSES),"documento_fixture_invalido")
        require(d["id"] not in docs,"documento_id_duplicado")
        require(d["present"] or d["review"]!="reviewed_fixture","ausencia_nao_pode_ser_revisada")
        docs[d["id"]]=d
    uniq([d["source_sha256"] for d in docs.values()],"documento_origem_duplicada")
    fact_ids=set();keys=set()
    for f in x["facts"]:
        exact(f,("id","document_id","kind","day","source_sha256","review"))
        require(ident(f["id"]) and ident(f["document_id"]) and enum(f["kind"],FACT_KINDS) and hashok(f["source_sha256"]) and enum(f["review"],STATUSES),"fato_fixture_invalido")
        require(day(f["day"]).year==y,"fato_fora_do_ano_base")
        require(f["id"] not in fact_ids,"fato_id_duplicado");fact_ids.add(f["id"])
        key=(f["document_id"],f["kind"]);require(key not in keys,"fato_documental_duplicado");keys.add(key)
        require(f["document_id"] in docs,"fato_sem_documento")
        d=docs[f["document_id"]];require(f["source_sha256"]==d["source_sha256"] and d["present"],"fato_origem_divergente_ou_ausente")
        require(f["review"]!="reviewed_fixture" or d["review"]=="reviewed_fixture","fato_sem_revisao_documental")
    exports=[native_empty_receipt(q,y) for q in x["exports"]]
    uniq([q["source_sha256"] for q in exports],"export_origem_duplicada");uniq([q["period"] for q in exports],"export_periodo_duplicado")
    require(not set(q["source_sha256"] for q in exports)&set(d["source_sha256"] for d in docs.values()),"origem_duplicada_entre_documento_export")
    rules={}
    for r in x["rules"]:
        exact(r,("id","version","criterion","required_doc_kind","exercise","valid_from","valid_to","available_at","source_kind","source_sha256","official_source_url","verified_at","review_status","decision"))
        require(ident(r["id"]) and integer(r["version"],1,30) and enum(r["criterion"],CRITERIA) and enum(r["required_doc_kind"],DOC_KINDS) and integer(r["exercise"],e,e) and r["source_kind"]=="synthetic_placeholder" and hashok(r["source_sha256"]) and r["official_source_url"] is None and r["verified_at"] is None and r["review_status"]=="unverified" and r["decision"]=="requires_human_review","regra_nao_e_fixture_ou_verificacao_nao_autorizada")
        a,b=day(r["valid_from"]),day(r["valid_to"]);available=day(r["available_at"]);require(a<=b and a.year==e and b.year==e and available.year==e,"vigencia_fixture_invalida")
        key=(r["id"],r["version"]);require(key not in rules,"versao_duplicada");rules[key]=r
    for i in {k[0] for k in rules}:
        versions=sorted((k[1],r) for k,r in rules.items() if k[0]==i)
        require([v for v,r in versions]==list(range(1,len(versions)+1)),"lacuna_versao")
        require(all(day(a[1]["available_at"])<day(b[1]["available_at"]) for a,b in zip(versions,versions[1:])),"versoes_sem_ordem_temporal")
    return docs,exports,at
def inspect(x):
    docs,exports,at=_validate(x)
    active=[r for r in x["rules"] if day(r["valid_from"])<=at<=day(r["valid_to"]) and day(r["available_at"])<=at]
    conflicts=[]
    for i,a in enumerate(active):
        for b in active[i+1:]:
            if a["criterion"]==b["criterion"]:
                conflicts.append({"criterion":a["criterion"],"versions":[a["id"]+":"+str(a["version"]),b["id"]+":"+str(b["version"])],"status":"fixture_overlap_requires_human_review"})
    missing=["regra_oficial_nao_verificada","revisao_humana_necessaria"]
    structural=[]
    for d in docs.values():
        if not d["present"]:structural.append("documento_ausente:"+d["id"])
        elif d["review"]!="reviewed_fixture":structural.append("documento_pendente:"+d["id"])
    structural.extend("fato_pendente:"+f["id"] for f in x["facts"] if f["review"]!="reviewed_fixture")
    if not x["facts"]:structural.append("fatos_ausentes")
    if not exports:structural.append("export_vazio_fixture_ausente")
    for criterion in sorted(CRITERIA):
        if not any(r["criterion"]==criterion for r in active):structural.append("regra_fixture_indisponivel_no_corte:"+criterion)
    for r in active:
        if not any(d["kind"]==r["required_doc_kind"] and d["present"] and d["review"]=="reviewed_fixture" for d in docs.values()):structural.append("tipo_documental_pendente:"+r["required_doc_kind"])
    if conflicts:structural.append("conflito_vigencia_fixture")
    out={"schema":REPORT,"contract":"financeiro.impostos.bridge.v0","status":"indeterminado","structural_status":"requires_review" if structural else "fixture_structure_consistent","scope":"synthetic_structural_review_only","year_base":x["year_base"],"exercise":x["exercise"],"as_of":x["as_of"],"source_sha256":native_sha(x),"documents_count":len(docs),"facts_count":len(x["facts"]),"empty_exports":exports,"rule_review":[{"id":r["id"],"version":r["version"],"exercise":r["exercise"],"source_sha256":r["source_sha256"],"review_status":"unverified","available_at_cutoff":r in active} for r in x["rules"]],"rule_conflicts":conflicts,"missing":sorted(set(missing+structural)),"official_rule_verified":False,"legal_calculation":False,"legal_advice":False,"obligation_determined":False,"exemption_determined":False,"personal_data":False,"submission":False,"automatic_import":False}
    out["receipt_sha256"]=native_sha(out);return out
def export_review(x,destination):
    out=inspect(x);p=Path(destination);require(p.suffix.lower()==".json" and p.parent.resolve()==p.parent and not p.is_symlink(),"destino_json_novo_explicito")
    with p.open("x",encoding="utf8") as f:json.dump(out,f,ensure_ascii=False,indent=2,allow_nan=False)
    return out
