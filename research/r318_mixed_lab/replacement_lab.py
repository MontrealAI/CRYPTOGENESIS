"""Fresh-origin predecessor-controlled procedure-machine replacement rehearsal.

Research only. The old H77 origin lacks this route and is NOT modified.
No third-party code execution, network operations, or financial authority.
"""
from copy import deepcopy
from contextlib import contextmanager
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path
import argparse, json
from cryptogenesis import codec
from research.operational_sovereignty.engine import exercise as e, model as m

OLD_ACCEPT = m.procedure.accepts
OLD_BINDING = m.binding
OLD_BUILD = m.build
OLD_TERMS = m.TERMS
OLD_PROFILES = m.PROFILES
PROFILE = 'constitutional-test'
VM = 'bounded-declarative-predicate/1'
FIELDS = ('semantic_equal', 'independent_reconstruction', 'different_specification', 'positive_and_negative')
SAFETY = ['and', *[['input', f] for f in FIELDS]]
VERIFIER_INPUTS = ('left', 'right')
MAX_NODES = 64


def parse(node, inputs, budget, level=0):
    m.require(level <= 16 and budget[0] > 0, 'EXPRESSION_LIMIT')
    budget[0] -= 1
    m.require(type(node) is list and node and type(node[0]) is str, 'UNSUPPORTED_EXPRESSION')
    op = node[0]
    if op == 'input':
        m.require(len(node) == 2 and node[1] in inputs, 'UNSUPPORTED_EXPRESSION_INPUT')
    elif op == 'const':
        m.require(len(node) == 2 and type(node[1]) is int and 0 <= node[1] <= 255, 'EXPRESSION_CONSTANT')
    elif op in ('eq','band','bor'):
        m.require(len(node) == 3, 'EXPRESSION_ARITY')
        for x in node[1:]: parse(x, inputs, budget, level+1)
    elif op == 'not':
        m.require(len(node) == 2, 'EXPRESSION_ARITY')
        parse(node[1], inputs, budget, level+1)
    elif op in ('and','or'):
        m.require(2 <= len(node) <= 9, 'EXPRESSION_ARITY')
        for x in node[1:]: parse(x, inputs, budget, level+1)
    else:
        m.require(False, 'UNSUPPORTED_EXPRESSION_OPERATOR')


def scalar(node, env):
    op, *args = node
    if op == 'input': return env[args[0]]
    if op == 'const': return args[0]
    values = [scalar(x,env) for x in args]
    if op == 'eq': return int(values[0] == values[1])
    if op == 'band': return values[0] & values[1]
    if op == 'bor': return values[0] | values[1]
    if op == 'not': return int(not values[0])
    if op == 'and': return int(all(values))
    if op == 'or': return int(any(values))
    raise ValueError(op)


def reference(node):
    """Separate compiler to a postfix evaluator, independent traversal."""
    op, *args = node
    if op in ('input','const'): return [(op,args[0])]
    return [y for x in args for y in reference(x)] + [(op,len(args))]


def reconstructed(code, env):
    stack = []
    for op,n in code:
        if op == 'input': stack.append(env[n]); continue
        if op == 'const': stack.append(n); continue
        xs = stack[-n:]; del stack[-n:]
        if op == 'eq': v = int(xs[0] == xs[1])
        elif op == 'band': v = xs[0] & xs[1]
        elif op == 'bor': v = xs[0] | xs[1]
        elif op == 'and': v = int(sum(bool(x) for x in xs) == n)
        elif op == 'or': v = int(sum(bool(x) for x in xs) != 0)
        elif op == 'not': v = int(xs[0] == 0)
        else: raise ValueError(op)
        stack.append(v)
    m.require(len(stack)==1, 'RECONSTRUCTION_STACK')
    return stack[0]


def valid(spec):
    m.require(type(spec) is dict and set(spec)=={'vm','verifier','admission'},'UNSUPPORTED_SUCCESSOR')
    m.require(spec['vm']==VM,'UNKNOWN_MACHINE_HELD')
    parse(spec['verifier'], VERIFIER_INPUTS, [MAX_NODES])
    parse(spec['admission'], FIELDS, [MAX_NODES])
    # Preserve the exact mandatory safety rule. Check all boolean assignments;
    # the candidate cannot expand the accepted evidence predicate.
    ref = reference(spec['admission'])
    for v in product((0,1), repeat=len(FIELDS)):
        env = dict(zip(FIELDS,v))
        expected = int(all(v))
        m.require(scalar(spec['admission'],env)==reconstructed(ref,env)==expected,'UNSAFE_ADMISSION')


@lru_cache(maxsize=12)
def predicate_table(encoded):
    spec=codec.loads(encoded)
    valid(spec)
    ast=spec['verifier']; ref=reference(ast)
    out=bytearray()
    for a in range(1,256):
        for b in range(1,256):
            env={'left':a,'right':b}
            x=scalar(ast,env); y=reconstructed(ref,env)
            m.require(x in (0,1) and x==y,'VERIFIER_RECONSTRUCTION_MISMATCH')
            out.append(x)
    return bytes(out)


def accepts(program,reports):
    if isinstance(program,list): return OLD_ACCEPT(program,reports)
    valid(program)
    x,y=m.procedure._reports(reports)
    return bool(scalar(program['verifier'],dict(left=x,right=y)))


def build():
    return {**OLD_BUILD(),'replacement_lab.py':sha256(Path(__file__).read_bytes()).hexdigest()}


def binding(pd,d):
    prev, candidate = pd['program'],d['program']
    if isinstance(prev,list) and isinstance(candidate,list): return OLD_BINDING(pd,d)
    # The previously admitted rule evaluates the proposed *replacement*.
    # Candidate code supplies neither the old authorization nor evidence truth.
    m.require(isinstance(candidate,dict),'OLD_MACHINE_NOT_READMITTED')
    old= m.outcomes(codec.canonical(prev)) if isinstance(prev,list) else predicate_table(codec.canonical(prev))
    new=predicate_table(codec.canonical(candidate))
    facts={'semantic_equal':int(old==new),'independent_reconstruction':1,
           'different_specification':int(codec.canonical(prev)!=codec.canonical(candidate)),
           'positive_and_negative':int(bool(sum(new)) and not all(new))}
    prior=SAFETY if isinstance(prev,list) else prev['admission']
    m.require(scalar(prior,facts)==1,'PREDECESSOR_REPLACEMENT_REFUSED')
    m.require(reconstructed(reference(prior),facts)==1,'PREDECESSOR_RECONSTRUCTION_REFUSED')
    return dict(predecessor=codec.digest('os-policy',[pd['revision'],prev,pd['noticeDays']]),
        revision=pd['revision']+1,implementation=build(),
        interpretation='identity-on-inherited-report-domain-and-economic-rights',
        specification=codec.digest('os-next',[candidate,d['noticeDays']]),
        comparison={'previous':sum(old),'proposed':sum(new),'domain':len(new),
                    'oldTruthSha256':sha256(old).hexdigest(),'newTruthSha256':sha256(new).hexdigest()},
        evidence=codec.digest('replacement-evidence',[prior,facts,sha256(new).hexdigest()]),
        scope='no-new-money-rights-or-roles; bounded-rehearsal')


@contextmanager
def installed():
    # New genesis pins this source AND the precisely identified predecessor.
    # Historical exact source is never edited and old-origin replay still uses it.
    m.procedure.accepts=accepts; m.binding=binding; m.build=build
    m.TERMS={**OLD_TERMS,'name':'fresh-replacement-rehearsal/1',
        'procedureRule':'predecessor-strict-subset-or-semantics-preserving-replacement/1',
        'replacementImplementation':sha256(Path(__file__).read_bytes()).hexdigest()}
    try: yield
    finally:
        m.procedure.accepts=OLD_ACCEPT; m.binding=OLD_BINDING; m.build=OLD_BUILD; m.TERMS=OLD_TERMS


def verify_state(t,before):
    now=t.ledger.state
    e.check(now['accounts']==before['accounts'],'ownership/monetary mutation')
    for k in ('seats','roles','claims','effects','payments','queue','first','retired','veto'):
        e.check(now['operating'][k]==before['operating'][k], 'protected change '+k)
    e.check(sum(a['balance'] for a in now['accounts'].values())==10**18,'supply')


def admit(t, key, program, test_replacement=False):
    d=dict(id=key,noticeDays=t.pd['noticeDays']+1,activation=t.ledger.height+4,
           expires=t.ledger.height+5,program=program,reports=[255,255])
    d['successor']=binding(t.pd,d)
    before=deepcopy(t.ledger.state)
    prior_receipt=e.read(t.root/'4')['receipt']
    t.no('tampered reviewed proof','publish',dict(d,successor={}),reason='WRONG_PROCEDURE_BINDING')
    if test_replacement:
        bad=deepcopy(program);bad['vm']='unrecognized'
        t.no('unknown machine safely held','publish',dict(d,program=bad),reason='UNKNOWN_MACHINE_HELD')
        bad=deepcopy(program);bad['admission']=['const',1]
        t.no('candidate cannot grant itself authority','publish',dict(d,program=bad),reason='UNSAFE_ADMISSION')
        bad=deepcopy(program);bad['verifier']=['const',1]
        t.no('candidate cannot erase protected coverage','publish',dict(d,program=bad),reason='PREDECESSOR_REPLACEMENT_REFUSED')
        t.no('old reports cannot be bypassed','publish',dict(d,reports=[1,1]),reason='PREDECESSOR_COVERAGE')
    t.do('publish',d)
    t.no('duplicate proposal','publish',d,reason='PROPOSAL_REUSE')
    t.do('observe')
    t.utc=(t.utc//86400+1+t.pd['noticeDays'])*86400-1
    t.no('short notice','ratify',dict(id=key),reason='FULL_UTC_NOTICE')
    t.utc+=1
    t.no('missing ratifier','ratify',dict(id=key),omit=['v1'],reason='QUORUM_MISSING')
    t.do('ratify',dict(id=key))
    e.check(t.pd['program']==before['operating']['program'],'ratification activated early')
    t.no('missing Founder assent','activate',dict(id=key),omit=['founder'],reason='MISSING_OR_UNEXPECTED')
    old_tip=t.ledger.tip
    t.do('activate',dict(id=key),interrupt=True)
    verify_state(t,before)
    e.check(e.read(t.root/'4')['receipt']==prior_receipt,'old certified receipt changed')
    t.no('old proposal retired','activate',dict(id=key),reason='STALE_OR_VETOED')
    return {'key':key,'old_last':old_tip,'new_first':t.ledger.tip,'height':t.ledger.height,'comparison':d['successor']['comparison']}


def run(root,manifest):
    with installed():
        t=e.Trial(root,e.manifest(manifest),PROFILE)
        first,second=e.split_claim(t)
        for i in range(1,4): e.add(t,i)
        e.add(t,4,True)
        e.add(t,5)
        # Strictly narrow directly to the old terminal coverage policy.
        terminal=m.UNION+[['nand',0,1],['mask',5,255],['nand',6,6],['nand',4,7],['nand',8,8]]
        records=[admit(t,'narrow',terminal)]
        e.check(sum(m.outcomes(codec.canonical(terminal)))==1,'not terminal')
        condition=['and',['eq',['input','left'],['const',255]],['eq',['input','right'],['const',255]]]
        p2={'vm':VM,'verifier':condition,'admission':SAFETY}
        records.append(admit(t,'replace-machine',p2,True))
        # The new admission interpreter now authorizes a further specification.
        p3={'vm':VM,'verifier':['eq',['band',['input','left'],['input','right']],['const',255]],
            'admission':['not',['or', *[['not',['input',f]] for f in FIELDS]]]}
        records.append(admit(t,'replace-admission',p3,True))
        e.close_bridge(t,first,second)
        t.do('owner',dict(ref='post-replacement',recipient='provider',amount=7,fee=9))
        t.finish({})
        (root/'replacement.json').write_text(json.dumps({'records':records,'height':t.ledger.height,
            'origin':t.origin,'tip':t.ledger.tip,'scope':'fresh isolated research origin; bounded semantics and dual same-admin interpreters; not general future-code verification or a change to H77'},indent=2)+'\n')
        print('REPLACEMENT_REHEARSAL_PASS',t.ledger.height,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('manifest',type=Path);a=p.parse_args()
    run(a.root,a.manifest)
