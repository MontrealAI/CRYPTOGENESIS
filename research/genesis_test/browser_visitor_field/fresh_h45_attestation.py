"""One-window observations from separate, authenticated operator consoles.
No vault, key operations, provider actions or network listener. The application
must bind each console to its own trusted input, never to the gateway stream.
"""
from ipaddress import IPv4Address
from fresh_h45_link import binding, fingerprint, need
from fresh_h45_relay import encode, parse
from fresh_h45_publication import pin

SCHEMA='community-00001-attended-browser/1'
STEPS=('locked','rebuilt','https-3','grant','https-4','registration-verified',
       'payment','https-5','receipt-verified')


def descriptor(plan,authority,packet,ip,client,server,ttl,now):
    from fresh_h45_provider import inspect
    inspect(plan)
    stop=plan['stop']['at']
    need(type(ttl) is int and ttl>0 and type(now) is int
         and plan['approved_from']<=now<stop<=now+3600
         and binding(plan['run'],client,server,stop)==plan['owner_channel']
         and pin(authority) and pin(packet) and authority!=packet)
    host=IPv4Address(ip)
    need(str(host)==ip and host.is_global and not host.is_multicast)
    return encode(dict(schema=SCHEMA,run=plan['run'],ip=ip,stop=stop,ttl=ttl,
                       authority=authority,packet_pin=packet,client=client,server=server))


class Controller:
    """Use with Gateway.announce, Operator.independent and PrivateIO.observe.
    The private notice carries no wallet code or session credential.
    """
    def __init__(self,plan,ip,client,server,ttl,clock,notice,read_owner,read_browser):
        from copy import deepcopy
        self.plan=deepcopy(plan)
        self.route=ip,client,server,ttl
        self.clock,self.notice=clock,notice
        self.read_owner,self.read_browser=read_owner,read_browser
        self.cursor=-1
        self.decision=None
        self.observed={}
        self.challenges=set()

    def announce(self,run,authority,packet,stop):
        need(self.cursor==-1 and run==self.plan['run'] and stop==self.plan['stop']['at'])
        self.cursor=None
        raw=descriptor(self.plan,authority,packet,*self.route,int(self.clock()))
        self.notice(raw,fingerprint(raw))
        self.cursor=0

    def take(self,kind,run,stop,read,challenge):
        pos,self.cursor=self.cursor,None
        now=int(self.clock())
        need(type(pos) is int and 0<=pos<len(STEPS) and STEPS[pos]==kind
             and run==self.plan['run'] and stop==self.plan['stop']['at']
             and self.plan['approved_from']<=now<stop)
        # The requested value is deliberately absent from the query.
        value=read(kind,run,stop,challenge)
        need(pin(value) and now<=int(self.clock())<stop)
        if kind=='rebuilt':self.decision=value
        if kind=='registration-verified':need(value==self.observed['grant'])
        if kind=='payment':need(value!=self.observed['grant'])
        if kind=='receipt-verified':need(value==self.observed['payment'])
        self.observed[kind]=value
        self.cursor=pos+1
        return value

    def independent(self,kind,run,stop):
        need(kind in ('locked','rebuilt','https-3','https-4','https-5'))
        return self.take(kind,run,stop,self.read_owner,None)

    def observe(self,kind,challenge,stop):
        pos,self.cursor=self.cursor,None
        need(kind in ('grant','registration-verified','payment','receipt-verified')
             and pin(self.decision) and pin(challenge) and challenge not in self.challenges)
        self.challenges.add(challenge)
        self.cursor=pos
        run=self.plan['run']
        value=self.take(kind,run,stop,self.read_browser,challenge)
        return dict(run=run,decision=self.decision,kind=kind,challenge=challenge,
                    id=value,at=int(self.clock()))


def attended(raw,expected,*,stage,funded,backend,confirm_rebuild,observe,local_unlock,entry):
    """On the prepared owner workstation only. expected is independently pinned.
    No file location, approval or unlock code is accepted from the gateway.
    """
    import os,time
    from fresh_h45_attended import attend,isolation
    from owner_local_h4 import private
    isolation()
    stage=private(stage)
    need(type(raw) is bytes and 0<len(raw)<=2048 and pin(expected) and fingerprint(raw)==expected)
    d=parse(raw)
    need(set(d)==set('schema run ip stop ttl authority packet_pin client server'.split())
         and d.pop('schema')==SCHEMA and type(d['ttl']) is int and d['ttl']>0
         and type(d['stop']) is int and time.time()<d['stop']<=time.time()+3600
         and all(pin(d[k]) for k in ('run','authority','packet_pin','client','server'))
         and d['authority']!=d['packet_pin'])
    binding(d['run'],d['client'],d['server'],d['stop'])
    need(fingerprint((stage/'owner-link/local.der').read_bytes())==d['client'])
    claims,sponsor=(stage/name for name in ('h45-claims','h45-sponsor'))
    for p in (claims,sponsor):
        p.mkdir(mode=0o700,exist_ok=True)
        private(p)
    need(not any(claims.glob('fresh-owner-sponsor-*.claim')) and not any(sponsor.iterdir()))
    approvals=[d['authority']]
    def confirm(value,reports,run,stop):
        need(run==d['run'] and stop==d['stop'] and pin(reports) and pin(value)
             and time.time()<stop and not os.path.lexists(stage/'STOP'))
        if value!=approvals[-1]:
            need(len(approvals)==1 and confirm_rebuild(run,reports,stop)==value)
            approvals.append(value)
        return True
    return attend(**d,stage=stage,claims=claims,sponsor=sponsor,funded=funded,backend=backend,
                  confirm=confirm,observe=observe,local_unlock=local_unlock,entry=entry)
