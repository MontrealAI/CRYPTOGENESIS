"""Mac session adapter. Only independently acquired owner decisions are accepted.
The provider bridge supplies fresh readback. It cannot authorize an owner.
"""
from copy import deepcopy
from fresh_h45_provider import digest,pin
from fresh_h45_receipts import need
from fresh_h45_binding import bind_active
from fresh_h45_rebind import verify_transition
from fresh_h45_observer import observe
from fresh_h45_link import binding


class Operator:
    def __init__(self,*,plan,prior,authority,rows,scope,scope_pin,client,server,packet_pin,
                 provider,closeout,independent,clock):
        bind_active(plan,prior,authority,rows,int(clock()))
        run=plan['run']
        stop=plan['stop']['at']
        need(digest(scope)==scope_pin and scope['run']==run and pin(packet_pin)
             and binding(run,client,server,stop)==plan['owner_channel']
             and digest(dict(run=run,source=scope['addresses'][-1]+'/32',port=443))==plan['phone_route'])
        self.plan=deepcopy(plan)
        self.authority=authority
        self.prior=deepcopy(prior)
        self.rows=deepcopy(rows)
        self.scope,self.scope_pin=deepcopy(scope),scope_pin
        self.locked_pin=packet_pin
        self.provider,self.clock=provider,clock
        self.stop_and_reconcile=closeout.stop_and_reconcile
        self.ensure_closed=closeout.ensure_closed
        self.independent=independent
        self._locked=None
        self._changed=False

    @property
    def locked_receipt(self):
        return self._locked

    @locked_receipt.setter
    def locked_receipt(self,value):
        need(self._locked is None and pin(value))
        # A public challenge digest on its own confers no signing authority.
        # Require the same digest independently from the attended machine.
        seen=self.independent('locked',self.plan['run'],self.plan['stop']['at'])
        need(seen==value)
        self._locked=value

    def observe(self,phase,challenge):
        return observe(self.provider,self.plan,self.scope,self.scope_pin,phase,challenge,self.clock)

    def bound_channels(self,run,phone,channel,decision,reports):
        need(pin(self._locked) and self.plan['run']==run and self.plan['phone_route']==phone
             and self.plan['owner_channel']==channel and self.authority==decision
             and digest(self.rows)==reports==self.prior['reports']
             and self.plan['approved_from']<=self.clock()<self.plan['stop']['at'])
        return True

    def confirm_rebuild(self,proposal,prior_pin,renewed,current):
        need(not self._changed and pin(self._locked) and prior_pin==self.authority==digest(self.prior))
        self._changed=True
        plan,decision=proposal
        need(current['height']==3 and current['walletFloor']['head']==digest(renewed)
             and current['walletFloor']['tip']==self.plan['floor']
             and plan==dict(self.plan,gateway_build=plan['gateway_build'])
             and plan['gateway_build']!=self.plan['gateway_build']
             and decision==dict(self.prior,plan=digest(plan)))
        approval=self.independent('rebuilt',plan['run'],plan['stop']['at'])
        verify_transition(proposal,approval,self.rows,int(self.clock()))
        self.plan,self.authority=deepcopy(plan),approval
        return approval
