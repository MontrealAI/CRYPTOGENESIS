import unittest,os,time,subprocess,sys
from unittest.mock import patch
from fresh_h45_supervise_desk import run,allowed,digest

class Wiring(unittest.TestCase):
    def setUp(self):
        stop=int(time.time())+30
        self.deadline=stop+180
        spec=dict(group='group',hosts=list('abcde'),stop=dict(name='stop',at=stop),
                  cleanup=[dict(name=k) for k in ('in','out','owner')])
        self.scope=dict(controls=spec,controls_pin=digest(spec),addresses=['fixture'],
            cloud=dict(schedule_group='group',hosts=spec['hosts'],expires=self.deadline+1))
        self.extra=[dict(Name='fallback')]
    def test_exact_sets(self):
        a,b=allowed(self.scope,self.extra)
        self.assertEqual([len(c['schedules']) for c in a.values()],[5,4])
        self.assertEqual([len(c['schedules']) for c in b.values()],[4,0])
        self.assertRaises(ValueError,allowed,self.scope,[dict(Name='stop')])
    def test_separate_processes(self):
        def launch(send,args):
            fds=args[-2:]
            code='import os,sys;d,p=map(int,sys.argv[1:]);'
            if send:code+='os.write(d,b"record");os.write(p,b"pin")'
            else:code+='assert os.read(d,6)==b"record" and os.read(p,3)==b"pin"'
            return subprocess.Popen([sys.executable,'-ISB','-c',code,*map(str,fds)],
                                    env={},pass_fds=fds)
        def runner(*args):
            proc=args[-1](-1) if len(args)==4 else args[-1](-1,-1)
            self.assertEqual(proc.wait(timeout=3),0)
        with patch('fresh_h45_supervise_desk.protected',runner),patch('fresh_h45_supervise_desk.watch',runner):
            run(None,self.scope,digest(self.scope),self.extra,digest(self.extra),self.deadline,
                lambda *a:launch(True,a),lambda *a:launch(False,a))
