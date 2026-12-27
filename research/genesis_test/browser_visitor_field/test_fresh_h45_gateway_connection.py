import unittest,shlex
from fresh_h45_gateway_connection import command
from fresh_h45_gateway_install import inventory,MODULES
from fresh_h45_relay import encode
from fresh_h45_link import fingerprint


class Connect(unittest.TestCase):
    def test_fixed(self):
        for mode in ('control','publication'):
            argv=shlex.split(command(mode,*['a'*64]*5))
            self.assertEqual(argv[-5],mode)
            compile(argv[6],'<guest-check>','exec')
        self.assertRaises(ValueError,command,'other',*['a'*64]*5)

    def test_inventory(self):
        run='a'*64
        files={k:run for k in ('index.html','fr.html','verify.js',*map(str,range(19)))}
        build=encode(dict(files=files))
        pins={'initial/'+k:v for k,v in files.items()}
        pins.update({'fresh_h45_'+m+'.py':run for m in MODULES})
        pins.update({'units/omega-h45-'+run+s:run for s in ('.socket','.service','-close.timer','-close.service')})
        pins.update({'initial/build.json':fingerprint(build),'relay.json':run,'gateway.py':run})
        doc=dict(files=pins,initial=fingerprint(build),relay=run,edge=run)
        self.assertEqual(len(pins),len(MODULES)+29)
        self.assertEqual(len(inventory(run,doc,build)),4)
        pins['initial/fr.html']='0'*64
        self.assertRaises(ValueError,inventory,run,doc,build)
