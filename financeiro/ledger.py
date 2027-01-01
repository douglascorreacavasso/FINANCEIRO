from __future__ import annotations
from contextlib import contextmanager,closing
from datetime import date
from decimal import Decimal,InvalidOperation
import hashlib,json,re,sqlite3,unicodedata,uuid
from pathlib import Path

CURRENCIES={'BRL','USD','EUR'}
MAX_MINOR=10**12
MAX_BATCH=1000
GENESIS='0'*64
SCHEMA_VERSION=1
class LedgerError(ValueError): pass

def canon(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def sha(obj):
    return hashlib.sha256(canon(obj).encode('utf-8')).hexdigest()
def text(v,label,limit=120):
    if type(v) is not str or not 1<=len(v.strip())<=limit or any(ord(c)<32 for c in v):
        raise LedgerError(f'{label} inválido')
    return v.strip()
def iso(v):
    if type(v) is not str or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',v):raise LedgerError('Data AAAA-MM-DD')
    try:return date.fromisoformat(v).isoformat()
    except ValueError as e: raise LedgerError('Data inválida') from e
def month(v):
    if type(v) is not str or not re.fullmatch(r'\d{4}-\d{2}',v):raise LedgerError('Mês AAAA-MM')
    iso(v+'-01');return v
def minor(v,currency):
    if currency not in CURRENCIES:raise LedgerError('Moeda não suportada; BRL, USD, EUR')
    if type(v) not in (str,int,Decimal):raise LedgerError('Valor decimal em texto; não float')
    s=str(v)
    if not re.fullmatch(r'\d{1,12}(?:[.,]\d{1,2})?',s):raise LedgerError('Valor positivo, até 2 casas decimais')
    try:n=int(Decimal(s.replace(',','.'))*100)
    except InvalidOperation as e:raise LedgerError('Valor inválido') from e
    if not 0<n<=MAX_MINOR:raise LedgerError('Valor fora dos limites')
    return n
def display(n):return f'{Decimal(n)/100:.2f}'
def norm(v):return unicodedata.normalize('NFKC',v).casefold()

SCHEMA="""
CREATE TABLE IF NOT EXISTS meta(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL);
INSERT OR IGNORE INTO meta VALUES(1,0);
CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY,name TEXT NOT NULL,currency TEXT NOT NULL CHECK(currency IN ('BRL','USD','EUR')));
CREATE TABLE IF NOT EXISTS rules(id TEXT NOT NULL,version INTEGER NOT NULL,query TEXT NOT NULL,category TEXT NOT NULL,priority INTEGER NOT NULL,valid_from TEXT NOT NULL,valid_to TEXT,source TEXT NOT NULL,PRIMARY KEY(id,version));
CREATE TABLE IF NOT EXISTS entries(seq INTEGER PRIMARY KEY AUTOINCREMENT,id TEXT UNIQUE NOT NULL,account TEXT NOT NULL REFERENCES accounts(id),currency TEXT NOT NULL,day TEXT NOT NULL,description TEXT NOT NULL,amount_minor INTEGER NOT NULL CHECK(amount_minor<>0),kind TEXT NOT NULL CHECK(kind IN ('income','expense','reversal')),category TEXT NOT NULL,rule_id TEXT,rule_version INTEGER,review TEXT NOT NULL,source_sha TEXT NOT NULL,record_id TEXT NOT NULL,reversal_of TEXT UNIQUE REFERENCES entries(id),prev_hash TEXT NOT NULL,event_hash TEXT NOT NULL UNIQUE,UNIQUE(source_sha,record_id),FOREIGN KEY(rule_id,rule_version) REFERENCES rules(id,version));
CREATE TABLE IF NOT EXISTS reviews(seq INTEGER PRIMARY KEY AUTOINCREMENT,entry_id TEXT NOT NULL REFERENCES entries(id),category TEXT NOT NULL,reason TEXT NOT NULL,rule_id TEXT,rule_version INTEGER,at_revision INTEGER NOT NULL,FOREIGN KEY(rule_id,rule_version) REFERENCES rules(id,version));
CREATE TRIGGER IF NOT EXISTS no_review_update BEFORE UPDATE ON reviews BEGIN SELECT RAISE(ABORT,'revisão imutável'); END;
CREATE TRIGGER IF NOT EXISTS no_review_delete BEFORE DELETE ON reviews BEGIN SELECT RAISE(ABORT,'revisão imutável'); END;
CREATE TRIGGER IF NOT EXISTS no_entry_update BEFORE UPDATE ON entries BEGIN SELECT RAISE(ABORT,'histórico imutável'); END;
CREATE TRIGGER IF NOT EXISTS no_entry_delete BEFORE DELETE ON entries BEGIN SELECT RAISE(ABORT,'histórico imutável'); END;
CREATE TRIGGER IF NOT EXISTS no_rule_update BEFORE UPDATE ON rules BEGIN SELECT RAISE(ABORT,'regras versionadas'); END;
CREATE TRIGGER IF NOT EXISTS no_rule_delete BEFORE DELETE ON rules BEGIN SELECT RAISE(ABORT,'regras versionadas'); END;
CREATE TRIGGER IF NOT EXISTS no_account_update BEFORE UPDATE ON accounts BEGIN SELECT RAISE(ABORT,'conta imutável'); END;
CREATE TRIGGER IF NOT EXISTS no_account_delete BEFORE DELETE ON accounts BEGIN SELECT RAISE(ABORT,'conta imutável'); END;
"""
ENTRY_FIELDS=('id','account','currency','day','description','amount_minor','kind','category','rule_id','rule_version','review','source_sha','record_id','reversal_of')

class Ledger:
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self._conn()) as db:
            db.executescript(SCHEMA)
            db.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
    def _conn(self):
        db=sqlite3.connect(self.path,timeout=5,isolation_level=None)
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA busy_timeout=5000')
        return db
    @contextmanager
    def transaction(self,expected=None):
        with closing(self._conn()) as db:
            db.execute('BEGIN IMMEDIATE')
            try:
                current=db.execute('SELECT revision FROM meta WHERE id=1').fetchone()[0]
                if expected is not None and current!=expected:raise LedgerError('Revisão mudou; refaça a prévia')
                yield db
                db.execute('UPDATE meta SET revision=revision+1 WHERE id=1')
                db.commit()
            except BaseException:
                db.rollback();raise
    def revision(self):
        with closing(self._conn()) as db:return db.execute('SELECT revision FROM meta').fetchone()[0]
    def accounts(self):
        with closing(self._conn()) as db:return [dict(r) for r in db.execute('SELECT * FROM accounts ORDER BY id')]
    def add_account(self,account,name,currency):
        account=text(account,'Conta',40);name=text(name,'Nome')
        if currency not in CURRENCIES:raise LedgerError('Moeda não suportada')
        with self.transaction() as db:
            old=db.execute('SELECT * FROM accounts WHERE id=?',(account,)).fetchone()
            if old:
                if (old['name'],old['currency'])!=(name,currency):raise LedgerError('Conta já existe com dados distintos')
                return
            db.execute('INSERT INTO accounts VALUES(?,?,?)',(account,name,currency))
    def rules(self):
        with closing(self._conn()) as db:return [dict(r) for r in db.execute('SELECT * FROM rules ORDER BY id,version')]
    def add_rule(self,rule_id,query,category,priority,valid_from,valid_to=None,source='manual'):
        rid=text(rule_id,'Regra',40);query=text(query,'Contém',100);category=text(category,'Categoria',60)
        source=text(source,'Fonte',120); start=iso(valid_from);end=iso(valid_to) if valid_to else None
        if end and end<start:raise LedgerError('Vigência invertida')
        if type(priority) is not int or not 0<=priority<=100:raise LedgerError('Prioridade 0 a 100')
        with self.transaction() as db:
            version=db.execute('SELECT COALESCE(MAX(version),0)+1 FROM rules WHERE id=?',(rid,)).fetchone()[0]
            db.execute('INSERT INTO rules VALUES(?,?,?,?,?,?,?,?)',(rid,version,query,category,priority,start,end,source))
        return version
    def _classify(self,db,description,day,manual=None):
        if manual:return text(manual,'Categoria',60),None,None,'manual'
        rows=db.execute('SELECT * FROM rules WHERE valid_from<=? AND (valid_to IS NULL OR valid_to>=?) ORDER BY id,version DESC',(day,day))
        # Latest effective version of each rule; no fallback to prior version if new condition differs.
        latest={}
        for r in rows:latest.setdefault(r['id'],r)
        hits=[r for r in latest.values() if norm(r['query']) in norm(description)]
        if not hits:return 'A revisar',None,None,'pending'
        best=max(r['priority'] for r in hits); winners=[r for r in hits if r['priority']==best]
        if len(winners)!=1:return 'A revisar',None,None,'conflict'
        r=winners[0]
        return r['category'],r['id'],r['version'],'rule'
    def _normalize(self,db,raw,source_sha,record):
        if not isinstance(raw,dict) or not {'account','currency','day','description','amount','kind'}<=set(raw):
            raise LedgerError('Campos obrigatórios ausentes')
        if set(raw)-{'account','currency','day','description','amount','kind','category','record_id'}:raise LedgerError('Campo desconhecido')
        account=text(raw['account'],'Conta',40);currency=raw['currency']
        acct=db.execute('SELECT * FROM accounts WHERE id=?',(account,)).fetchone()
        if not acct or acct['currency']!=currency:raise LedgerError('Conta inexistente ou moeda incompatível')
        day=iso(raw['day']);description=text(raw['description'],'Descrição',300); kind=raw['kind']
        if kind not in ('income','expense'):raise LedgerError('Tipo deve ser income ou expense')
        amount=minor(raw['amount'],currency)*(1 if kind=='income' else -1)
        cate,rule,ver,review=self._classify(db,description,day,raw.get('category'))
        return dict(id=sha([source_sha,record])[:32],account=account,currency=currency,day=day,description=description,amount_minor=amount,kind=kind,category=cate,rule_id=rule,rule_version=ver,review=review,source_sha=source_sha,record_id=record,reversal_of=None)
    def _existing(self,db,item):
        r=db.execute('SELECT * FROM entries WHERE source_sha=? AND record_id=?',(item['source_sha'],item['record_id'])).fetchone()
        if r:
            fields=('account','currency','day','description','amount_minor','kind','reversal_of')
            if any(r[k]!=item[k] for k in fields):raise LedgerError('Chave duplicada com conteúdo conflitante')
            return dict(r)
        return None
    def _append(self,db,item):
        if self._existing(db,item):return False
        prev=db.execute('SELECT event_hash FROM entries ORDER BY seq DESC LIMIT 1').fetchone()
        ph=prev[0] if prev else GENESIS; eh=sha({'prev':ph,'event':item})
        keys=ENTRY_FIELDS+('prev_hash','event_hash')
        db.execute(f"INSERT INTO entries({','.join(keys)}) VALUES({','.join('?' for _ in keys)})",tuple(item[k] for k in ENTRY_FIELDS)+(ph,eh))
        return True
    def preview(self,records,source_sha):
        if type(source_sha) is not str or not re.fullmatch('[0-9a-f]{64}',source_sha):raise LedgerError('SHA da fonte inválido')
        if not isinstance(records,list) or not 1<=len(records)<=MAX_BATCH:raise LedgerError('Limite de lote 1–1000')
        with closing(self._conn()) as db:
            db.execute('BEGIN')
            revision=db.execute('SELECT revision FROM meta').fetchone()[0];items=[];seen=set()
            for i,raw in enumerate(records):
                if not isinstance(raw,dict):raise LedgerError('Linha inválida')
                rec=text(raw.get('record_id',str(i+1)),'Registro',80)
                if rec in seen:raise LedgerError('Registro repetido dentro do lote')
                seen.add(rec)
                item=self._normalize(db,raw,source_sha,rec);old=self._existing(db,item)
                items.append({'status':'duplicate' if old else 'new','event':item})
            obj={'revision':revision,'source_sha':source_sha,'records':records,'items':items}
            return {**obj,'preview_sha':sha(obj)}
    def commit(self,preview):
        p={k:v for k,v in preview.items() if k!='preview_sha'}
        if sha(p)!=preview.get('preview_sha'):raise LedgerError('Prévia adulterada')
        # Reconstruct every event from raw input under same revision. Never trust fields in caller's preview.
        with self.transaction(preview['revision']) as db:
            count=0;duplicates=0;seen=set()
            if not re.fullmatch('[0-9a-f]{64}',preview['source_sha']):raise LedgerError('Origem inválida')
            if not 1<=len(preview['records'])<=MAX_BATCH:raise LedgerError('Lote excede limites')
            for i,raw in enumerate(preview['records']):
                rec=text(raw.get('record_id',str(i+1)),'Registro',80)
                if rec in seen:raise LedgerError('Registro repetido')
                seen.add(rec);item=self._normalize(db,raw,preview['source_sha'],rec)
                if self._append(db,item):count+=1
                else:duplicates+=1
        return {'inserted':count,'duplicates':duplicates,'revision':preview['revision']+1,'preview_sha':preview['preview_sha']}
    def add_manual(self,raw,request_id=None):
        sid=text(request_id or uuid.uuid4().hex,'ID manual',80)
        return self.commit(self.preview([raw],sha(['manual',sid])))
    def entries(self,period=None,kind=None):
        clauses=[];params=[]
        if period:clauses.append('substr(day,1,7)=?');params.append(month(period))
        if kind:
            if kind not in ('income','expense','reversal'):raise LedgerError('Tipo inválido')
            clauses.append('kind=?');params.append(kind)
        q='SELECT * FROM entries'+(' WHERE '+' AND '.join(clauses) if clauses else '')+' ORDER BY day,seq'
        with closing(self._conn()) as db:
            db.execute('BEGIN')
            return self._effective(db,q,params)
    def _effective(self,db,q,params):
            rows=[dict(r) for r in db.execute(q,params)]
            for r in rows:
                latest=db.execute('SELECT * FROM reviews WHERE entry_id=? ORDER BY seq DESC LIMIT 1',(r['id'],)).fetchone()
                r['effective_category']=latest['category'] if latest else r['category']
                r['effective_review']='reviewed' if latest else r['review']
            return rows
    def reverse(self,entry_id,day,reason,expected=None):
        day=iso(day);reason=text(reason,'Motivo',200)
        with self.transaction(expected) as db:
            r=db.execute('SELECT * FROM entries WHERE id=?',(entry_id,)).fetchone()
            if not r or r['kind']=='reversal':raise LedgerError('Lançamento inválido para estorno')
            if day<r['day']:raise LedgerError('Estorno não pode anteceder lançamento')
            if db.execute('SELECT 1 FROM entries WHERE reversal_of=?',(entry_id,)).fetchone():raise LedgerError('Lançamento já estornado')
            item={k:r[k] for k in ENTRY_FIELDS};item.update(id=sha(['reversal',entry_id])[:32],day=day,description='Estorno: '+reason,amount_minor=-r['amount_minor'],kind='reversal',review='manual-reversal',source_sha=sha(['reversal',entry_id]),record_id='1',reversal_of=entry_id)
            self._append(db,item)
        return item['id']
    def summary(self,period):
        return self._summarize(self.entries(month(period)))
    def _summarize(self,rows):
        out={}
        for r in rows:
            d=out.setdefault(r['currency'],{'income_minor':0,'expense_minor':0,'reversal_minor':0,'balance_minor':0,'pending':0,'count':0})
            n=r['amount_minor']; d['balance_minor']+=n;d['count']+=1
            if r['kind']=='income':d['income_minor']+=n
            elif r['kind']=='expense':d['expense_minor']-=n
            else:d['reversal_minor']+=n
            d['pending']+=int(r['effective_review'] in ('pending','conflict'))
        return out
    def review(self,entry_id,category,reason,expected=None,*,recalculate=False):
        reason=text(reason,'Motivo',160)
        with self.transaction(expected) as db:
            row=db.execute('SELECT * FROM entries WHERE id=?',(entry_id,)).fetchone()
            if row is None:raise LedgerError('Registro não encontrado')
            if recalculate:
                category,rid,ver,status=self._classify(db,row['description'],row['day'])
                if status!='rule':raise LedgerError('Reclassificação exige regra única válida')
            else:category=text(category,'Categoria',60);rid=ver=None
            revision=db.execute('SELECT revision FROM meta').fetchone()[0]+1
            db.execute('INSERT INTO reviews(entry_id,category,reason,rule_id,rule_version,at_revision) VALUES(?,?,?,?,?,?)',(entry_id,category,reason,rid,ver,revision))
    def review_history(self):
        with closing(self._conn()) as db:return [dict(r) for r in db.execute('SELECT * FROM reviews ORDER BY seq')]
    def verify_chain(self):
        prev=GENESIS
        with closing(self._conn()) as db:
            for r in db.execute('SELECT * FROM entries ORDER BY seq'):
                item={k:r[k] for k in ENTRY_FIELDS}
                if r['prev_hash']!=prev or r['event_hash']!=sha({'prev':prev,'event':item}):return False
                prev=r['event_hash']
        return True
    def export_preview(self,period):
        period=month(period)
        with closing(self._conn()) as db:
            db.execute('BEGIN')
            rows=self._effective(db,'SELECT * FROM entries WHERE substr(day,1,7)=? ORDER BY day,seq',[period]); summary=self._summarize(rows)
            ids={r['id'] for r in rows}
            reviews=[dict(q) for q in db.execute('SELECT * FROM reviews ORDER BY seq') if q['entry_id'] in ids]
            revision=db.execute('SELECT revision FROM meta').fetchone()[0]
        obj={'schema':'financeiro.export.v1','period':period,'revision':revision,'rows':rows,'summary':summary,'historical':True,'reviews':reviews,'bridge':{'impostos':'review-only','legal_rules':[]}}
        return {**obj,'sha256':sha(obj)}

    def book_balance_snapshot(self,period):
        """Read-only cumulative ledger movement from zero, not bank/account balance."""
        period=month(period)
        with closing(self._conn()) as db:
            db.execute("BEGIN")
            revision=db.execute("SELECT revision FROM meta WHERE id=1").fetchone()[0]
            accounts={r["id"]:{"account":r["id"],"currency":r["currency"],"opening_minor":0,"income_minor":0,"expense_minor":0,"reversal_minor":0,"net_minor":0,"closing_minor":0,"count_in_period":0,"earliest_entry":None} for r in db.execute("SELECT id,currency FROM accounts ORDER BY id")}
            prev=GENESIS
            for r in db.execute("SELECT * FROM entries ORDER BY seq"):
                item={k:r[k] for k in ENTRY_FIELDS}
                if r["prev_hash"]!=prev or r["event_hash"]!=sha({"prev":prev,"event":item}):raise LedgerError("Histórico divergente; saldo escritural recusado")
                prev=r["event_hash"];a=accounts.get(r["account"])
                if a is None or a["currency"]!=r["currency"]:raise LedgerError("Conta/moeda divergente")
                when=iso(r["day"]);m=when[:7];n=r["amount_minor"]
                if type(n) is not int or (r["kind"]=="income" and n<=0) or (r["kind"]=="expense" and n>=0) or n==0:raise LedgerError("Movimento divergente")
                if m>period:continue
                a["earliest_entry"]=min(a["earliest_entry"] or when,when)
                if m<period:a["opening_minor"]+=n;continue
                a["count_in_period"]+=1;a["net_minor"]+=n
                if r["kind"]=="income":a["income_minor"]+=n
                elif r["kind"]=="expense":a["expense_minor"]-=n
                elif r["kind"]=="reversal":a["reversal_minor"]+=n
                else:raise LedgerError("Tipo de movimento divergente")
            totals={}
            fields=("opening_minor","income_minor","expense_minor","reversal_minor","net_minor","closing_minor","count_in_period")
            for a in accounts.values():
                a["closing_minor"]=a["opening_minor"]+a["net_minor"]
                if a["income_minor"]-a["expense_minor"]+a["reversal_minor"]!=a["net_minor"]:raise LedgerError("Equação de movimento divergente")
                t=totals.setdefault(a["currency"],{k:0 for k in fields})
                for k in fields:t[k]+=a[k]
        out={"schema":"financeiro.book-balance/1","period":period,"revision":revision,"ledger_head":prev,"accounts":list(accounts.values()),"currency_totals":totals,"opening_basis":"cumulative_recorded_entries_from_zero; no bank confirmation","bank_balance_verified":False,"scope":"educational local ledger movement only; no conversion or decision"}
        return {**out,"sha256":sha(out)}
    def verify_book_balance(self,snapshot):
        try:return type(snapshot) is dict and snapshot==self.book_balance_snapshot(snapshot["period"])
        except (LedgerError,ValueError,KeyError,TypeError):return False
