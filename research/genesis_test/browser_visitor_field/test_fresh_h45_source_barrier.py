import time,sys,unittest
from unittest.mock import Mock,patch
from fresh_h45_field_run import deliver_sources,source_receipt,SEATS


class SourceBarrier(unittest.TestCase):
    def run_case(self,mode):
        plan={'stop':{'at':int(time.time())+15}}
        gates={s:dict(plan=plan,seat=s,transport={},decision=b'',decision_sha='',known_hosts=b'') for s in SEATS}
        timers=Mock()
        timers.live.return_value={'armed':True}
        calls=[]
        def claim(*args,seat,**kw):
            calls.append(seat)
            data=source_receipt(seat)
            rc=0
            if seat==SEATS[1]:
                if mode=='wrong':data=source_receipt(SEATS[0])
                if mode=='extra':data+=b'extra'
                if mode=='exit':rc=1
                if mode=='changed':timers.live.return_value={}
            return [sys.executable,'-ISB','-c','import sys;sys.stdout.buffer.write(sys.stdin.buffer.read());sys.exit('+str(rc)+')'],data
        with patch('fresh_h45_transport.claim_delivery',side_effect=claim):
            def run():
                deliver_sources(plan,gates,None,None,time.time,{}, {},timers,{'armed':True})
            if mode=='success':
                run()
                self.assertEqual(calls,list(SEATS))
            else:
                self.assertRaises(ValueError,run)
                self.assertEqual(calls,list(SEATS[:2]))

    def test_success(self):
        self.run_case('success')

    def test_no_retry_or_later_delivery(self):
        for mode in ('wrong','extra','exit','changed'):
            with self.subTest(mode=mode):self.run_case(mode)
