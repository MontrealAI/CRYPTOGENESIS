"""Consume independently authenticated transport records. No approval writer.
The controller receives only two records, initial and post-renewal. The second
is restricted to replacement of the browser build within the original window.
"""
from copy import deepcopy
from fresh_h45_transport import validate_plan
from fresh_h45_link import need
from fresh_h45_provider import digest


class Decisions:
    def __init__(self,transport,known,receive,clock):
        self.transport,self.known=deepcopy(transport),known
        self.receive,self.clock=receive,clock
        self.phase='initial'
        self.initial=None
        self.receipts=[]

    def __call__(self,plan):
        phase,self.phase=self.phase,'hold'
        need(phase in ('initial','renewed'))
        start=int(self.clock())
        need(plan['approved_from']<=start<plan['stop']['at'])
        if phase=='renewed':
            need(self.initial['gateway_build']!=plan['gateway_build']
                 and plan==dict(self.initial,gateway_build=plan['gateway_build']))
        # Do not provide the desired digest, approval document, or transport
        # to the record reader. The other console must supply its own pins.
        raw,expected=self.receive(phase,plan['run'],plan['stop']['at'])
        now=int(self.clock())
        need(start<=now and type(raw) is bytes and 0<len(raw)<=8192)
        validate_plan(plan,raw,expected,self.transport,self.known,now)
        self.receipts.append(dict(phase=phase,plan=digest(plan),pin=expected,observed_at=now))
        if phase=='initial':
            self.initial=deepcopy(plan)
            self.phase='renewed'
        else:self.phase='done'
        return raw,expected
