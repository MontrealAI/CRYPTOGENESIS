"""Independent finite-game certificates, Python 3.10+. No producer import."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).parent
source = (HERE/'frontier-v3.json').read_bytes()
if sha256(source).hexdigest() != '8d39837d98e01eb9ecd3102f8541e82f610f1d8933be179b9b6fc1dfbbbc78d9':
    raise ValueError('unrecognized observations')
table = json.loads(source)
result = json.loads((HERE/'frontier.json').read_bytes())

def solve(matrix):
    # Solve M x = v 1 with unit total weight by rational row reduction.
    n = len(matrix)
    aug = [list(row)+[Fraction(-1),Fraction(0)] for row in matrix]
    aug.append([Fraction(1)]*n+[Fraction(0),Fraction(1)])
    for i in range(n+1):
        k=next(k for k in range(i,n+1) if aug[k][i])
        aug[k],aug[i]=aug[i],aug[k]
        scale=aug[i][i]
        aug[i]=[a/scale for a in aug[i]]
        for k in range(n+1):
            if i!=k:
                aug[k]=[a-b*aug[k][i] for a,b in zip(aug[k],aug[i])]
    x=[row[-1] for row in aug[:-1]]
    assert min(x)>=0 and sum(x)==1
    return x,aug[-1][-1]

def dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))

def matrix(rows):
    def normalize(row):
        vals=list(map(int,row))
        top=max(vals)
        return [Fraction(top-v,top-min(vals) or 1) for v in vals]
    return list(map(normalize,rows))

def certify(game, support, scenarios):
    sub=[[game[r][i] for i in support] for r in scenarios]
    x,v=solve(sub)
    y,w=solve(list(zip(*sub)))
    losses=[dot(x,[row[i] for i in support]) for row in game]
    lower=[dot(y,[col[r] for r in scenarios]) for col in zip(*game)]
    assert v==w==max(losses)==min(lower)
    worst=[max(col) for col in zip(*game)]
    reveal=dot(x,[worst[i] for i in support])
    return dict(indices=support,policies=[table['policies'][i] for i in support],
                weights=list(map(str,x)), weightDecimal=list(map(float,x)),
                scenarioIndices=scenarios,dualWeights=list(map(str,y)),
                minimax=str(v),value=float(v),bestPure=float(min(worst)),
                bestPureIndex=worst.index(min(worst)),revealed=float(reveal),gap=0)

def verify(key):
    old=matrix(table[key])
    challenge=matrix([r[key] for r in table['challenge']])
    assert len(old)==10 and len(challenge)==12
    assert all(len(row)==27 for row in old+challenge)
    original=certify(old,[5,23],[8,9])
    raw=result['v3'][key]
    assert raw['optimalRegret']==original['minimax'] and raw['weightFirst']==original['weights'][0]
    assert raw['revealedDraw']==original['revealed'] and raw['bestPure']==original['bestPure']
    x=list(map(Fraction,original['weights']))
    frozen=max(dot(x,[r[5],r[23]]) for r in challenge)
    assert float(frozen)==result['challenge'][key]['mixedMax']
    assert float(max(row[23] for row in challenge))==result['challenge'][key]['pureMax']
    return dict(original=original,extraFrozen=float(frozen),
                extraOnlyPostHoc=certify(challenge,[4,5],[1,11]),
                pooledPostHoc=certify(old+challenge,[5,6,23],[9,11,21]))

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    print(json.dumps({k:verify(k) for k in ['net_cents','after_reinvestment_net_cents']},indent=2))
