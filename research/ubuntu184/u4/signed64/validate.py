"""Check published control summaries against code and schedules. No cryptographic replay here."""
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
U4=HERE.parent
sys.path.insert(0,str(U4))
import batch
import contract as c
from contract import check
import rotating


def check_report(folder):
    plan=c.read(U4/'plan.json')
    check(c.encode(plan)==c.encode(batch.profiles()),'source and programme')
    plan_hash=c.sha(U4/'plan.json')
    def report(name):
        row=c.read(folder/(name+'.json'))
        check(row['control']==c.sha(HERE/(name+'.py')) and row['plan']==plan_hash
              and row['dispatch'] is False and row['score'] is False,'control binding')
        return row
    launch=report('launcher')
    check(launch['launcher']==plan['launcher'] and launch['operator']==plan['operator'] and
          launch['invalid_invocations_refused']==7 and launch['properties_checked']==20 and
          launch['stop_no_clobber'] is True and launch['status_detected_stop'] is True and
          launch['terminal_approval_exercised'] is False and launch['unit_started'] is False,'unit control')
    links=report('links')
    check(links['reader']==c.sha(U4/'beacon.py') and links['identities']==64 and
          links['signatures_checked']==128 and links['links']==2 and
          links['accepted_per_link']==links['quorum']==43 and
          links['live'] is False and links['capacity'] is False and
          links['rejected']==[f'{case} target {e}' for e in (2,3)
                              for case in ('short','missing','wrong role','wrong epoch')],'direct links')
    native=report('control')
    check(native['live_identities'] is None and native['service'] is False and native['capacity'] is False
          and native['wheel']==c.sovereign.WHEEL and native['provider']==c.pilot.PROVIDER,'wheel or scope')
    cfg=c.config(64,dict(logical_cpus=1,proof=1<<30))
    cells=[x for x in c.programme(cfg) if x['arm']=='sovereign' and x['repeat']==0]
    archives=set()
    for row,cell in zip(native['results'],cells,strict=True):
        check(row['kind']==cell['kind'] and row['schedule']==cell['schedule'] and row['offers']==cell['offered']
              and row['signed_roles']==cfg['n'] and row['maximum_seats']==cfg['topology']['committee']
              and row['supply']==900000 and row['terminal_escrow']==0,'schedule or settlement')
        check(set(row['evidence'])=={'certificates.jsonl','rows.json','genesis.json','binding.json'}
              and all(re.fullmatch('[0-9a-f]{64}',x) for x in
                      [*row['evidence'].values(),row['archive_sha256'],row['balances']])
              and row['archive_bytes']>0 and row['archive_sha256'] not in archives,'archive metadata')
        archives.add(row['archive_sha256'])
        service=False
        seats=cfg['topology']['founding']
        proposals=assigned=included=0
        events=list(rotating.schedule(cfg,cell))
        for label,data in events:
            service |= label=='work'
            if service:
                proposals+=1
                assigned+=seats
                included+=2*seats//3+1
            # The outgoing committee certifies the handoff itself.
            if label=='handoff':
                seats=data
        expected={p:dict(assigned=assigned,performed=assigned,included=included)
                  for p in ('prevote','precommit','application')}
        expected['proposal']=dict(assigned=proposals,performed=proposals,included=proposals)
        check(row['height']==len(events) and c.encode(row['duties'])==c.encode(expected),'duty totals')
        if cell['kind']=='payment':
            control=dict(height=182,completed=34,status='HOLD',dispatch=False,score=False)
            check(c.encode(row['truncated_control'])==c.encode(control),'incomplete fixture promoted')


if __name__=='__main__':
    check(len(sys.argv) in (1,2),'optional report directory only')
    check_report(Path(sys.argv[1]) if len(sys.argv)==2 else HERE)
    print('Consistent offline controls. Physical stage unchanged.')
