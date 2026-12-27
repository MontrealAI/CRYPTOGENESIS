from unittest import TestCase
from unittest.mock import patch
import sys,time
from fresh_h45_gateway_connection import Gateway,encode,fingerprint


class Startup(TestCase):
    def scenario(self,fault):
        run='a'*64
        stop=int(time.time())+20
        plan=dict(run=run,owner_channel='b'*64,stop=dict(at=stop),gateway_build='d'*64)
        args=dict(run=run,channel=plan['owner_channel'],stop=stop,expires=stop-10)
        launched=[]
        notices=[]
        def local(cfg,p,mode,remaining):
            launched.append(mode)
            label='publication:' if mode=='publication' else 'listening:'
            script='import sys;'
            if mode==fault:
                script+='sys.stderr.write("private-no-print Permission denied");sys.exit(3)'
            else:
                script+='v='+repr((label+run).encode())+';sys.stdout.buffer.write(len(v).to_bytes(4,"big")+v);sys.stdout.flush();sys.stdin.buffer.read()'
            return [sys.executable,'-ISB','-c',script]
        g=Gateway({},fingerprint(encode({})),args,None,None,lambda *a:fingerprint(b'conf'),
                  lambda:True,lambda *a:notices.append(a))
        with patch('fresh_h45_gateway_connection.transport',local),patch('fresh_h45_gateway_connection.command',lambda m,*a:m),patch('fresh_h45_gateway_connection.render',return_value=({},b'conf')),patch('fresh_h45_instance_connect.refresh'):
            if fault:
                with self.assertRaises(RuntimeError) as e:g(plan,'e'*64,'f'*64)
                self.assertIn(fault+' exit 3',str(e.exception))
                self.assertNotIn('private-no-print',str(e.exception))
                self.assertFalse(notices)
                self.assertFalse(g.procs)
                if fault=='publication':self.assertEqual(launched,['publication'])
            else:
                control,publication,close=g(plan,'e'*64,'f'*64)
                try:
                    self.assertEqual(launched,['publication','control'])
                    self.assertIs(control.reader,g.procs[1].stdout)
                    self.assertIs(publication.reader,g.procs[0].stdout)
                    self.assertEqual(len(notices),1)
                finally:close()
    def test_both(self):self.scenario(None)
    def test_no_publication(self):self.scenario('publication')
    def test_no_control(self):self.scenario('control')
