import sys,itertools
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from necessity.native import *
def run(path):
    def read(k):return loads((path/(k+'.json')).read_bytes())
    g=read('genesis');v=read('views');tr=read('trace')
    l=Ledger(g);check(snapshot(l)==v[0],'genesis')
    for h in range(1,4):
        l.commit(read('%03d'%h));check(snapshot(l)==v[h],'state')
    l.validate_proposal(read('prior-vote')['body'])
    record=read('004')
    for phase in ['prevote','precommit']:
        for a in record[phase]['signatures']:
            partial=deepcopy(record);del partial[phase]['signatures'][a]
            try:l.commit(partial)
            except ValueError as e:check('5 distinct' in str(e) and pin(l)==v[3]['pin'],'unexpected refusal')
            else:raise ValueError('four accepted')
    l.commit(record);check(snapshot(l)==v[4] and l.state['validators']==g['base']['validators'],'final state')
    try:l.commit(record)
    except ValueError:check(snapshot(l)==v[4],'duplicate changed head')
    else:raise ValueError('duplicate settlement')
    return pin(l)
folder=Path(sys.argv[2])
pins=[run(folder/''.join(t)) for t in itertools.combinations('1234567',3)]
print(digest('NW05/final-pins',pins))
