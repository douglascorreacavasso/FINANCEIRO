"""Structural educational snapshot verification. No tax, advice or real ledger access."""
import re,json
from .ledger import LedgerError,sha,month,iso,ENTRY_FIELDS,CURRENCIES,MAX_MINOR
HEX=re.compile(r'^[0-9a-f]{64}$')
ID=re.compile(r'^[0-9a-f]{32}$')
MAX_REPORT_ROWS=10000
MAX_REVIEW_ROWS=50000
SUMMARY=('income_minor','expense_minor','reversal_minor','balance_minor','pending','count')
COLS=['id','day','account','currency','description','amount_minor','kind','effective_category','effective_review','reversal_of','event_hash']
def need(v): 
    if not v:raise LedgerError('Relatório não conciliado; revise a origem')
def integer(v,lo=None,hi=None):return type(v) is int and (lo is None or v>=lo) and (hi is None or v<=hi)
def fields(obj,names):return isinstance(obj,dict) and set(obj)==set(names)
def strict_json(raw):
    def pairs(xs):
        d={}
        for k,v in xs:need(k not in d);d[k]=v
        return d
    try:return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(LedgerError('Número inválido')))
    except (ValueError,UnicodeError,RecursionError,TypeError) as e:raise LedgerError('JSON de relatório inválido') from e
def _verify_snapshot(out):
    need(fields(out,('schema','period','revision','rows','summary','historical','reviews','bridge','sha256')))
    need(out['schema']=='financeiro.export.v1' and out['historical'] is True and out['bridge']=={'impostos':'review-only','legal_rules':[]} and integer(out['revision'],0))
    period=month(out['period'])
    need(isinstance(out['rows'],list) and len(out['rows'])<=MAX_REPORT_ROWS and isinstance(out['reviews'],list) and len(out['reviews'])<=MAX_REVIEW_ROWS and isinstance(out['summary'],dict))
    need(type(out['sha256']) is str and HEX.fullmatch(out['sha256']) and sha({k:v for k,v in out.items() if k!='sha256'})==out['sha256'])
    rows=out['rows'];ids={};seqs=set();sources=set();reversals=set();prior=None
    for r in rows:
        need(fields(r,(*ENTRY_FIELDS,'seq','prev_hash','event_hash','effective_category','effective_review')))
        need(type(r['id']) is str and ID.fullmatch(r['id']) and r['id'] not in ids and integer(r['seq'],1) and r['seq'] not in seqs)
        need(type(r['currency']) is str and r['currency'] in CURRENCIES and iso(r['day'])[:7]==period and integer(r['amount_minor'],-MAX_MINOR,MAX_MINOR) and r['amount_minor']!=0)
        need(all(type(r[k]) is str and 0<len(r[k])<=limit for k,limit in [('account',40),('description',520),('category',60),('effective_category',60),('record_id',80)]))
        need(all(type(r[k]) is str and HEX.fullmatch(r[k]) for k in ('source_sha','prev_hash','event_hash')))
        need((r['source_sha'],r['record_id']) not in sources);sources.add((r['source_sha'],r['record_id']))
        need(r['kind'] in ('income','expense','reversal') and r['review'] in ('manual','pending','conflict','rule','manual-reversal'))
        if r['kind']=='reversal':
            need(type(r['reversal_of']) is str and ID.fullmatch(r['reversal_of']) and r['reversal_of']!=r['id'] and r['reversal_of'] not in reversals and r['review']=='manual-reversal');reversals.add(r['reversal_of'])
            need(r['id']==sha(['reversal',r['reversal_of']])[:32] and r['source_sha']==sha(['reversal',r['reversal_of']]) and r['record_id']=='1')
        else:
            need(r['reversal_of'] is None and (r['amount_minor']>0)==(r['kind']=='income') and r['review']!='manual-reversal' and r['id']==sha([r['source_sha'],r['record_id']])[:32])
        need((r['rule_id'] is None and r['rule_version'] is None) or (type(r['rule_id']) is str and integer(r['rule_version'],1)))
        need(r['event_hash']==sha({'prev':r['prev_hash'],'event':{k:r[k] for k in ENTRY_FIELDS}}))
        order=(r['day'],r['seq']);need(prior is None or prior<order);prior=order;ids[r['id']]=r;seqs.add(r['seq'])
    # Period snapshots may omit intervening rows and reversals from other months; never assert global chain completeness.
    ordered=sorted(rows,key=lambda r:r['seq'])
    for a,b in zip(ordered,ordered[1:]):
        if b['seq']==a['seq']+1:need(b['prev_hash']==a['event_hash'])
    for r in rows:
        if r['kind']=='reversal' and r['reversal_of'] in ids:
            a=ids[r['reversal_of']];need(a['kind']!='reversal' and a['account']==r['account'] and a['currency']==r['currency'] and a['amount_minor']==-r['amount_minor'] and a['day']<=r['day'] and a['seq']<r['seq'])
    latest={};last=0
    for v in out['reviews']:
        need(fields(v,('seq','entry_id','category','reason','rule_id','rule_version','at_revision')) and integer(v['seq'],last+1) and v['entry_id'] in ids and integer(v['at_revision'],1,out['revision']))
        need(type(v['category']) is str and 0<len(v['category'])<=60 and type(v['reason']) is str and 0<len(v['reason'])<=160)
        need((v['rule_id'] is None and v['rule_version'] is None) or (type(v['rule_id']) is str and integer(v['rule_version'],1)))
        last=v['seq'];latest[v['entry_id']]=v
    summary={}
    for r in rows:
        v=latest.get(r['id']);need(r['effective_category']==(v['category'] if v else r['category']) and r['effective_review']==('reviewed' if v else r['review']))
        d=summary.setdefault(r['currency'],dict.fromkeys(SUMMARY,0));n=r['amount_minor'];d['balance_minor']+=n;d['count']+=1
        if r['kind']=='income':d['income_minor']+=n
        elif r['kind']=='expense':d['expense_minor']-=n
        else:d['reversal_minor']+=n
        d['pending']+=int(r['effective_review'] in ('pending','conflict'))
    need(set(out['summary'])==set(summary))
    for currency,v in out['summary'].items():need(fields(v,SUMMARY) and all(integer(n) for n in v.values()) and v==summary[currency])
    return out
def excel_value(v):
    # 15 decimal digit bound to avoid loss in spreadsheet numeric displays.
    return str(v) if type(v) is int and abs(v)>999999999999999 else v

def verify_snapshot(out):
    try:return _verify_snapshot(out)
    except LedgerError:raise
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError,OverflowError) as e:raise LedgerError('Relatório estrutural inválido') from e
