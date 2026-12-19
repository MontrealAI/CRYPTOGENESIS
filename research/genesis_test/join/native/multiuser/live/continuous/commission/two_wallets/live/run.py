from core import Network
import os,asyncio,tempfile,time,sys
from pathlib import Path
base=Path(__file__).resolve().parent
if not __debug__: raise RuntimeError("Assertions needed")
with tempfile.TemporaryDirectory() as d:
 os.chdir(d)
 network=Network()
 print("TEST",network.doc["chain"],flush=True)
 for i in range(30):
    h=network.settle(network.lab.pay('sponsor','recipient',1))
    print(h,network.lab.current.tip[:18],flush=True)
 if '--wait' in sys.argv:
    for i in range(600):
        if (base/'ready').exists():break
        time.sleep(1)
 from testnet import trial
 asyncio.run(trial(network,base,Path(d)))
