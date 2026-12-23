"""Join protected private H3 reconciliation and the single-use native controller.
Run only inside the authenticated field parent with an outer STOP on exit.
"""
import os,select,subprocess
from fresh_h45_binding import read_floor
from fresh_h45_preview_delivery import claim_preview
from fresh_h45_provider import SEATS,H3,digest,verify
from fresh_h45_receipts import need
from fresh_h45_streams import _deadline,_transfer,_abort
from fresh_h45_session import commission
from payment_h4_report_barrier import parse_report
from secrets import token_hex


def closed_report(argv,wire,stop):
    left=_deadline(stop)
    p=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                       bufsize=0,start_new_session=True)
    try:
        _transfer(p.stdin.fileno(),wire,left)
        p.stdin.close()
        fd=p.stdout.fileno()
        os.set_blocking(fd,False)
        buf=bytearray()
        while True:
            need(bool(select.select([fd],[],[],left())[0]))
            try:
                chunk=os.read(fd,16385-len(buf))
            except BlockingIOError:
                continue
            if not chunk:break
            buf.extend(chunk)
            need(len(buf)<=16384)
        need(p.wait(timeout=left())==0)
        raw=bytes(buf)
        parse_report(raw)
        return raw
    finally:
        _abort(p)


def reconcile(*,plan,claims,gates,observed,expected,expected_pin,funded,ttl,clock,preview_pins):
    need(preview_pins=={} and set(gates)==set(SEATS) and digest(expected)==expected_pin)
    first=gates[SEATS[0]]
    scope=dict(run=plan['run'],stop=plan['stop']['at'],decision=first['decision_sha'],
               h3_tip=H3,devices={n:plan['seats'][n]['volume'] for n in SEATS})
    for seat in SEATS:
        need(gates[seat]==dict(first,seat=seat) and gates[seat]['plan']==plan)
    replies={}
    for seat in SEATS:
        argv,raw,wire_pin=claim_preview(claims,gate=gates[seat],observed=observed,clock=clock)
        replies[seat]=closed_report(argv,raw,scope['stop'])
        preview_pins[seat]=wire_pin
    start=int(clock())
    challenge=token_hex(32)
    _,obs,_,_=observed(challenge)
    verify(plan,obs,challenge,'gateway-ready',start,int(clock()))
    need(digest(expected)==expected_pin)
    return read_floor(plan,funded,ttl,scope,digest(scope),replies,expected,int(clock()))


def field(*,timers,backups,backup_pin,gates,observed,expected,expected_pin,plan,
          claims,funded,ttl,clock,assemble,preview_pins=None):
    """The caller supplies the authenticated owner and publication conduits only
    after the four read-only SSH processes exit and the floor agrees."""
    run=plan['run']
    args=None
    delegated=False
    try:
        need(timers.s['run']==run)
        armed=timers.handoff(backups,backup_pin)
        need(all(armed[k]==dict(plan[k],armed=True) for k in ('stop','cleanup')))
        prior,rows=reconcile(plan=plan,claims=claims,gates=gates,observed=observed,
                    expected=expected,expected_pin=expected_pin,funded=funded,ttl=ttl,clock=clock,
                    preview_pins={} if preview_pins is None else preview_pins)
        args=assemble(prior,rows,timers)
        need(set(args)==set('prior_pin prior_raw backend roster stream operator edge observe inputs archive output'.split())
             and args['prior_pin']==digest(prior) and args['operator'].plan==plan
             and args['operator'].stop_and_reconcile==timers.stop_and_reconcile
             and args['operator'].ensure_closed==timers.ensure_closed)
        need(timers.live()==armed)
        delegated=True
        return commission(prior=prior,rows=rows,plan=plan,claims=claims,funded=funded,
                          ttl=ttl,clock=clock,**args)
    finally:
        if not delegated:
            try:
                if args is not None:
                    try:args['edge'].close()
                    finally:args['stream'].close()
            finally:
                timers.stop_and_reconcile(timers.s['run'])
