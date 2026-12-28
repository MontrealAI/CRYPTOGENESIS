"""Local broker exclusion and hold across reopen. Does not certify other hosts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys, subprocess
from cryptogenesis import codec
from cryptogenesis.ledger import LedgerError
from qualification.device_broker import SignerJournal

def run(path, root, child):
    g=codec.loads(path.read_bytes())
    alg,key=next(iter(g["validators"]["validator-0"]["keys"].items()))
    args=(root,codec.digest("genesis",g),"validator-0",alg,key)
    with SignerJournal(*args,initialize=not child) as journal:
        if child:
            try:
                with journal.exclusive_broker():
                    raise AssertionError("second owner")
            except LedgerError as exc:
                if "already owns" not in str(exc):
                    raise
                print("PASS second process refused")
            return
        with journal.exclusive_broker():
            subprocess.run([sys.executable,"-B",__file__,str(path),str(root)],check=True)
            journal.hold("operator-hold")
    with SignerJournal(*args) as journal:
        try:
            journal.require_available()
        except LedgerError as exc:
            if "signing is held" in str(exc):
                print("PASS reopened journal retained signing hold")
                return
        raise AssertionError("hold lost")

if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]),Path(sys.argv[2] if len(sys.argv)>2 else tmp),len(sys.argv)>2)
