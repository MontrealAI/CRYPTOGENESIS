#!/usr/bin/env python3
"""Read an authenticated operator copy of A's current event file; no sockets or service commands."""
import argparse,json,sys,time
from pathlib import Path
def proof(path,begin,end,now):
    if not begin<=now<end or end-begin>600000:raise ValueError('outside approved timing')
    data=path.read_bytes()
    if not data or len(data)>32768:raise ValueError('missing/bounded A log')
    ready=None
    for line in data.splitlines():
        event=json.loads(line)
        if event.get('event') in ('stopped','hold'):raise ValueError('A no longer ready')
        if event.get('event')=='listening':
            if set(event)!={'event','role','at'} or event.get('role')!='a':
                raise ValueError('unexpected listening witness')
            at=event.get('at')
            if not isinstance(at,int) or not begin<=at<=now or ready is not None:
                raise ValueError('stale/duplicate witness')
            ready=at
    if ready is None:raise ValueError('A not yet listening')
    return {'barrier':'A-listening','at':ready,'scope':'approved current window; authenticate event origin separately'}
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('event_file',type=Path);a.add_argument('start_ms',type=int);a.add_argument('end_ms',type=int)
    p=a.parse_args()
    try:print(json.dumps(proof(p.event_file,p.start_ms,p.end_ms,time.time_ns()//1_000_000),sort_keys=True))
    except (ValueError,OSError,TypeError,AttributeError):
        sys.exit('HOLD: cannot confirm A listening in the approved window')
