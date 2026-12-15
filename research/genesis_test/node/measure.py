"""Exercise the real observer transition on disposable loopback TEST transport only."""
import sys
import ssl
import time
import resource
from pathlib import Path
from unittest.mock import patch
from engine import (Node, Peers, connect, data, digest, keyless, migrate,
                    read, require, sha, submission, wallet_network)


def measure(out,transport,pin):
    keyless()
    totals=[0,0]
    receive,send=ssl.SSLSocket.read,ssl.SSLSocket.sendall

    def recv(sock,*args,**kwargs):
        value=receive(sock,*args,**kwargs)
        totals[0]+=value if isinstance(value,int) else len(value)
        return value

    def transmit(sock,data,*args,**kwargs):
        value=send(sock,data,*args,**kwargs)
        totals[1]+=len(data)
        return value

    path=out/'observer-v2.sqlite'
    db=connect(path,True)
    profile=read(out/'profile.json')
    checkpoint=digest(read(out/'2.json'))
    txid=submission.transaction_id(read(out/'pending.json'))
    node=Node(db,dict(profile=profile,pin=wallet_network.profile_pin(profile),
        first=digest(read(out/'1.json')),archive=False,origin=checkpoint),txid)
    old=out/'observer-v1'
    journal_sha=sha(data(old/'certificates.sqlite3',256*1024**2))
    peers=Peers(transport,pin,node.chain.chain_id)

    def sample(label,count):
        start,wall=time.process_time(),time.monotonic()
        totals[:]=[0,0]
        for _ in range(count):
            node.sync(out,expected=checkpoint,peers=peers)
        print(label,dict(read_bytes=totals[0],sent_bytes=totals[1],
              cpu_ms=int(1000*(time.process_time()-start)),wall_ms=int(1000*(time.monotonic()-wall)),
              max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,db_bytes=path.stat().st_size),flush=True)

    with patch.object(ssl.SSLSocket,'read',recv),patch.object(ssl.SSLSocket,'sendall',transmit):
        sample('initial',1)
        sample('steady-polls',3)
    migrate(node,old,journal_sha,out/'pending.json',txid)
    db.close()
    db=connect(path)
    restored=Node.load(db)
    require(restored.floor()==node.floor() and txid not in restored.seen,'lost pending payment')
    db.close()
    print('UPGRADE PASS',txid,flush=True)


if __name__=='__main__':
    measure(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
