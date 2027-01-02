"""Matched third arm: exact interning while retaining every native-authorized
object within an existing authenticated height. Same constructed H66 cadence
and actual raw-pool baseline as the reclamation comparison. No live claim."""
import json,argparse
from pathlib import Path
from threading import Thread
from qualification.distributed_peer import _Server
from committee_packet_channels import Handler,publish
from committee_framed_transport import need
from verify_committee_packet_shared_cache import packets_from
from verify_committee_packet_cache_reclaim import trial

def main(root):
    before,after,roster,t,p,pv,pc,apps,authorize,packets=packets_from(root)
    late=[(n,t+list(pv.values())+list(pc.values())+[apps[n]]+([p] if n==p['validator'] else [])) for n in roster]
    late_again=list(reversed(late));current=[(n,[apps[n]]) for n in roster];minimal=[(n,[]) for n in roster];early=[(n,[next(x for x in t if x['validator']==n)]) for n in roster]
    sequences={'stable_then_terminal':[late,late_again,current,minimal],'relay_churn_return':[late,current,early,late_again,minimal],'progress_then_terminal':[early,late,current,minimal]}
    server=_Server(('127.0.0.1',0),Handler);server.channel_snapshot=publish([]);server.framed_seals={};Thread(target=server.serve_forever,daemon=True).start()
    try:
        results={}
        for k,seq in sequences.items():
            r=trial(server,seq,authorize,'intern');need(r['states'][-1]['approved_objects']==133,'RETENTION');results[k]=r
        print(json.dumps(dict(scope='third arm identity interning only, retain authenticated height contents; matched constructed native-authenticated H66 objects over real loopback HTTP',origin=before.chain_id,tip=after.tip,scenarios=results),indent=2))
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
