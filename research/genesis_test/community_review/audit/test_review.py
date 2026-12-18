import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from review import gate,sha,raw,read
class Gate(unittest.TestCase):
    def test_substitution(self):
        cfg={'chain':'lab','genesis':{'validators':{'a':'A'}}}
        reading={'executable':'p','files':{'validator':'v'}}
        b={'scope':'isolated Experimental TEST','profile_sha256':sha(raw(cfg)),
           'seats':{'a':{'before':sha(raw(reading))}}}
        good=[b,sha(raw(b)),cfg,'a','A',reading]
        gate(*good)
        for index,value in [(1,'other'),(2,dict(cfg,chain='new')),(2,dict(cfg,fee=1)),(3,'b'),(4,'B'),
                            (5,dict(reading,executable='other')),(5,dict(reading,files={}))]:
            args=good.copy()
            args[index]=value
            with self.assertRaises(ValueError): gate(*args)
if __name__=='__main__': unittest.main()
