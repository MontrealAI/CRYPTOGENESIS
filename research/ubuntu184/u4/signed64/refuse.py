"""Mutation tests for the offline summaries. Only disposable copies are edited."""
from copy import deepcopy
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from validate import c, check, check_report


def run():
    check_report(HERE)
    cases=[
        ('control',('live_identities',),64,'wheel or scope'),
        ('control',('results',0,'truncated_control','status'),'PASS','incomplete fixture promoted'),
        ('control',('results',0,'duties','application','performed'),296,'duty totals'),
        ('control',('results',1,'terminal_escrow'),20,'schedule or settlement'),
        ('control',('results',2,'schedule'),'different','schedule or settlement'),
        ('control',('results',2,'height'),151,'duty totals'),
        ('control',('results',2,'archive_sha256'),'bad','archive metadata'),
        ('links',('quorum',),42,'direct links'),
        ('links',('reader',),'different','direct links'),
        ('launcher',('unit_started',),True,'unit control'),
        ('launcher',('plan',),'different','control binding'),
    ]
    with TemporaryDirectory() as d:
        folder=Path(d)
        originals={k:c.read(HERE/(k+'.json')) for k in ('launcher','links','control')}
        for key,src in originals.items():
            c.write(folder/(key+'.json'),src)
        for key,path,replacement,reason in cases:
            bad=deepcopy(originals[key])
            cursor=bad
            for member in path[:-1]:
                cursor=cursor[member]
            cursor[path[-1]]=replacement
            report=folder/(key+'.json')
            report.write_bytes(c.encode(bad))
            try:
                check_report(folder)
            except ValueError as error:
                check(str(error)==reason,'unexpected refusal '+str(error))
            else:
                raise AssertionError('accepted '+str(path))
            report.write_bytes(c.encode(originals[key]))
    print(len(cases),'inconsistent summaries rejected')


if __name__=='__main__':
    run()
