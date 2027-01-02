"""Distinct retained disposable signing fixture for detached examination."""
import sys,secrets
from pathlib import Path
from cryptogenesis import codec,crypto,wallet,ledger as L
import bivariate_preopening as b
def main(path):
    c=crypto.OpenSSLCrypto()
    keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in b.ROLES}
    public={n:{a:k.public_key for a,k in ks.items()}for n,ks in keys.items()}
    result=[]
    for epoch in range(1,5):
        ctx=dict(chain=secrets.token_hex(32),parent=secrets.token_hex(32),epoch=epoch,dealer='synthetic-contributor')
        s,a,z=[secrets.randbelow(b.P) for _ in range(3)]
        rows=b.coeff_rows(s,a,z,b.P)
        for omit in b.ROLES:
            group=sorted(set(b.ROLES)-{omit})
            members={n:b.statement(c,keys[n],ctx,n,rows[b.INDEX[n]],group)for n in group}
            freeze=b.freeze(c,public,ctx,group,members)
            openings={n:[b.hexval(i) for i in rows[b.INDEX[n]]]for n in group}
            expectation=b.digest(b'contribution',ctx,b.hexval(s))
            b.need(b.recover(c,public,freeze,openings)==expectation,'fixture original')
            result.append(dict(frozen=freeze,openings=openings,expected=expectation))
    path.write_bytes(codec.canonical(dict(schema='bivariate-preopening-disposable-fixture/1',public=public,cases=result)))
if __name__=='__main__':main(Path(sys.argv[1]))
