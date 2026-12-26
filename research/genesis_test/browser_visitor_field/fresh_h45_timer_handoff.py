"""Transition permission backups to exact rule timers, then retire on proved closure.
Use only with the existing sole operator and the independent control specification.
"""
from copy import deepcopy
from fresh_h45_schedule import request,read_exact
from fresh_h45_firewall import exact_firewall
from payment_provider_stop_readback import digest,need


class Timers:
    def __init__(self,closeout,scheduler,clock):
        self.closeout,self.scheduler,self.clock=closeout,scheduler,clock
        self.s=deepcopy(closeout.s)
        self.spec=self.s['controls']
        need(digest(self.spec)==self.s['controls_pin'] and scheduler.meta.region_name=='us-east-2',
             'wrong scope')
        self.group=self.spec['group']
        self.rows=[self.spec['stop'],*self.spec['cleanup']]
        self.jobs={r['name']:request(self.spec,r) for r in self.rows}
        need(len(self.s['addresses']) in (1,2) and len(self.jobs)==len(self.rows)==3+len(self.s['addresses']),'expected STOP and exact private rules')
        self.once=False

    def names(self):
        result=self.scheduler.list_schedules(GroupName=self.group)
        need(not result.get('NextToken'),'incomplete schedule list')
        return {v['Name'] for v in result['Schedules']}

    def unchanged(self,wanted):
        name=wanted['Name']
        item=self.scheduler.get_schedule(GroupName=self.group,Name=name)
        arn=f'arn:aws:scheduler:us-east-2:{self.spec["account"]}:schedule/{self.group}/{name}'
        need(wanted['GroupName']==self.group and item['Arn']==arn and
             not item.get('StartDate') and not item.get('EndDate') and
             all(item.get(k)==v for k,v in wanted.items()),'schedule changed')

    def remove(self,wanted):
        self.unchanged(wanted)
        self.scheduler.delete_schedule(GroupName=self.group,Name=wanted['Name'])

    def live(self):
        s=self.s
        _,rules=self.closeout.inspect()
        exact_firewall(rules,s['baseline'],s['baseline_pin'],self.spec,s['controls_pin'],
                       s['gateway'],s['endpoint'],'mac' if len(s['addresses'])==1 else 'cellular',s['addresses'])
        return read_exact(self.scheduler,self.spec,s['controls_pin'],self.clock)

    def handoff(self,backups,backup_pin):
        need(not self.once and digest(backups)==backup_pin,'unbound backups')
        self.once=True
        names=set(self.jobs)
        extra={j['Name'] for j in backups}
        need(len(extra)==len(backups) and extra and not extra&names and self.names()==names|extra,
             'unexpected job inventory')
        for j in backups:
            need(j['Target']['RoleArn']==self.spec['role'] and j['Target']['Arn'] in
                 ('arn:aws:scheduler:::aws-sdk:ec2:revokeSecurityGroupIngress',
                  'arn:aws:scheduler:::aws-sdk:ec2:revokeSecurityGroupEgress'),
                 'not a temporary cleanup backup')
            self.unchanged(j)
        initial=self.live()
        for j in backups:
            need(self.live()==initial,'exact replacement changed')
            self.remove(j)
        need(self.names()==names and self.live()==initial,'cutover incomplete')
        return initial

    def stop_and_reconcile(self,run):
        result=self.closeout.stop_and_reconcile(run)
        self.closeout.ensure_closed(run)
        remaining=self.names()
        need(remaining<=set(self.jobs),'unrelated schedules present')
        for row in reversed(self.rows):
            if row['name'] in remaining:
                self.closeout.ensure_closed(run)
                self.remove(self.jobs[row['name']])
        self.ensure_closed(run)
        return result

    def ensure_closed(self,run):
        receipt=self.closeout.ensure_closed(run)
        need(not self.names(),'timer retirement unconfirmed')
        return receipt
