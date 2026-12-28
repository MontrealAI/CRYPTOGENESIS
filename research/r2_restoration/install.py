"""Rebuild a separate, non-distributable R2 trial tree from the exact RC9 TEST wheel."""
from hashlib import sha256
from pathlib import Path
import os
import subprocess
import sys
import zipfile

WHEEL = "4e011b1d3fb3ac2762f7893d18d838850de55a5e2c8958ac8ed3c884b1d61ea5"
PATCH = "8c98e934976bfee6cbb80d39881f45d50fe35319166fe85bb4c20aedaeb60717"

def install(wheel, target):
    patch=Path(__file__).with_name("opening.patch").read_bytes()
    if sha256(wheel.read_bytes()).hexdigest()!=WHEEL or sha256(patch).hexdigest()!=PATCH:
        raise ValueError("wrong TEST wheel or review patch")
    target.mkdir(mode=0o700)
    with zipfile.ZipFile(wheel) as z:
        for name in z.namelist():
            if name.split('/')[0] in ("cryptogenesis","qualification","sovereign_compute"):
                z.extract(name,target)
    subprocess.run(["git","apply","--no-index","--whitespace=error","-"],cwd=target,
                   input=patch,check=True)
    command = "from qualification.chartered_controller import installed_host;print(installed_host())"
    subprocess.run([sys.executable,"-B","-c",command],cwd=target,check=True,
                   env={k:v for k,v in os.environ.items() if k!="PYTHONPATH"})

if __name__=="__main__":
    install(Path(sys.argv[1]), Path(sys.argv[2]))
