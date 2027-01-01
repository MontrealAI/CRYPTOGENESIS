"""Verified local extraction. Does not assemble a signing identity."""
from pathlib import Path
import sys,hashlib,zipfile,tempfile,subprocess
def main():
    if len(sys.argv)!=2:raise SystemExit("python3 -IB Install.py NEW_DIRECTORY")
    path=Path(__file__).resolve().parent/'Omega-Native-Follower-TEST.zip'
    if hashlib.sha256(path.read_bytes()).hexdigest()!='561241860ae9cdd6c35a8a76d51d7af1466a9b9a56ec9703c93d6085614a63dd':
        raise SystemExit('Native package mismatch / Empreinte du paquet invalide')
    with tempfile.TemporaryDirectory() as scratch:
        with zipfile.ZipFile(path) as z:z.extractall(scratch)
        subprocess.run([sys.executable,'-IB',str(Path(scratch)/'install.py'),sys.argv[1]],check=True)
if __name__=='__main__':main()
