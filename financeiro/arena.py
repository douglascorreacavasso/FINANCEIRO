"""ARENA P37: laboratório retrospectivo de condições didáticas sintéticas.

Não conecta ledger, mercado, contas, rede, moeda, apostas ou dispositivos.
"""
from dataclasses import dataclass,asdict
import hashlib,json
class ArenaError(ValueError):pass

AGENTS=('equilibrado','reserva','prioridade')
SCENARIOS=('rotina','pico','revisao')
LIMIT=1000
@dataclass(frozen=True,slots=True)
class Event:
    step:int
    available:int
    version:int
    demand:int
    priority:int
    def __post_init__(self):
        for k,lo,hi in (('step',1,32),('available',1,64),('version',1,8),('demand',0,30),('priority',0,1)):
            v=getattr(self,k)
            if type(v) is not int or not lo<=v<=hi:raise ArenaError('Registro sintético fora do contrato: '+k)
        if self.available<self.step:raise ArenaError('Disponibilidade anterior ao evento')
def fixture(scenario):
    if scenario not in SCENARIOS:raise ArenaError('Cenário desconhecido')
    demands={'rotina':(5,8,4,9,6,7,3,8),'pico':(3,15,5,20,4,18,7,9),'revisao':(6,5,11,4,10,8,6,9)}[scenario]
    a=[Event(i,i,1,d,int(i%3==0)) for i,d in enumerate(demands,1)]
    if scenario=='revisao':
        a.extend((Event(2,6,2,12,0),Event(4,9,2,7,0)))
    return tuple(a)
def snapshot(events,cutoff):
    """Versão retrospectiva disponível no corte, não previsão histórica."""
    if type(cutoff) is not int or not 1<=cutoff<=64:raise ArenaError('Corte deve ser inteiro entre 1 e 64')
    events=tuple(events)
    if not events or len(events)>256:raise ArenaError('Lista sintética inválida')
    by={};seen=set()
    for e in events:
        if not isinstance(e,Event):raise ArenaError('Evento inválido')
        key=(e.step,e.version)
        if key in seen:raise ArenaError('Versão duplicada')
        seen.add(key);by.setdefault(e.step,[]).append(e)
    result=[]
    for step,vs in sorted(by.items()):
        vs.sort(key=lambda z:z.version)
        if [x.version for x in vs]!=list(range(1,len(vs)+1)):raise ArenaError('Sequência de versões incompleta')
        if any(a.available>=b.available for a,b in zip(vs,vs[1:])):raise ArenaError('Disponibilidade não crescente')
        available=[x for x in vs if x.available<=cutoff]
        if available:result.append(available[-1])
    return tuple(result)
def allocation(agent,event,remaining):
    """Regras fixas de alocação de créditos em tarefas virtuais."""
    if agent=='equilibrado':wanted=min(event.demand,8)
    elif agent=='reserva':wanted=min(event.demand,max(0,remaining//4))
    elif agent=='prioridade':wanted=event.demand if event.priority else min(4,event.demand)
    else:raise ArenaError('Agente desconhecido')
    return min(remaining,wanted)
def evaluate(scenario='rotina',cutoff=8,budget=40,agents=AGENTS):
    if type(budget) is not int or not 1<=budget<=LIMIT:raise ArenaError('Créditos didáticos: 1 a 1000 inteiros')
    agents=tuple(agents)
    if not agents or len(set(agents))!=len(agents) or any(x not in AGENTS for x in agents):raise ArenaError('Selecione agentes distintos do catálogo didático')
    rows=snapshot(fixture(scenario),cutoff)
    common={'scope':'synthetic_educational_only','scenario':scenario,'cutoff':cutoff,'initial_credits':budget,'events':[asdict(r) for r in rows],'policy':'as_of_snapshot_fixed_rules_no_forecast'}
    digest=hashlib.sha256(json.dumps(common,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    results=[]
    for agent in agents:
        left=budget;trace=[];required=sum(e.demand for e in rows)
        for e in rows:
            used=allocation(agent,e,left);left-=used
            trace.append({'step':e.step,'version':e.version,'available':e.available,'demand':e.demand,'used':used,'remaining':left,'complete':used==e.demand})
        spent=budget-left
        results.append({'agent':agent,'completed':sum(x['complete'] for x in trace),'rounds':len(rows),'used':spent,'remaining':left,'unmet':required-spent,'trace':trace,'conditions_sha256':digest})
    receipt={'schema':'arena.educational.v1','conditions':common,'conditions_sha256':digest,'results':results,'real_money':False,'prediction':False,'external_actions':False}
    receipt['receipt_sha256']=hashlib.sha256(json.dumps(receipt,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return receipt

