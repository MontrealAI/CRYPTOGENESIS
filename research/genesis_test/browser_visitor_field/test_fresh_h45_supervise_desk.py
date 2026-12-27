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
        self.scope.update(run='1'*64,baseline=[],baseline_pin=digest([]))
        self.close=dict(self.scope,gateway='g',endpoint='e',temporary=[])
        del self.close['cloud']
        self.scope['cloud'].update(gateway_group='g',endpoint_group='e')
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
                lambda *a:launch(True,a),lambda *a:launch(False,a),closeout=self.close,
                closeout_pin=digest(self.close))

    def test_mixed_window_rejected(self):
        wrong=dict(self.close,run='2'*64)
        with patch('fresh_h45_supervise_desk.protected') as timer:
            self.assertRaises(ValueError,run,None,self.scope,digest(self.scope),self.extra,
                digest(self.extra),self.deadline,None,None,closeout=wrong,closeout_pin=digest(wrong))
            timer.assert_not_called()

    def test_timer_receives_exact_rules(self):
        from test_fresh_h45_live_plan import Plan,compose
        from fresh_h45_closeout import Closeout
        from unittest.mock import Mock
        f=Plan()
        f.setUp()
        with patch('fresh_h45_live_plan.sponsor',return_value={}):
            _,scope,close=compose(**f.kw)
        ec,sts=Mock(),Mock()
        ec.meta.region_name='us-east-2'
        sts.get_caller_identity.return_value=dict(Account=f.kw['cfg']['account'])
        def timer(aws,s,p,*args):
            guard=Closeout(ec,sts,s,p)
            self.assertEqual(set(guard.bound),{r['rule'] for r in f.kw['spec']['cleanup']})
        with patch('fresh_h45_supervise_desk.protected',side_effect=timer) as checked, \
             patch('fresh_h45_supervise_desk.time.time',return_value=903):
            run(None,scope,digest(scope),f.kw['backups'],f.kw['backup_pin'],1200,
                None,None,closeout=close,closeout_pin=digest(close))
            checked.assert_called_once()
