"""One fresh, encrypted TEST backup round trip between local SDK stores."""
from pathlib import Path
from tempfile import TemporaryDirectory
from secrets import token_urlsafe
from time import monotonic
import json,sys,subprocess
from cryptogenesis.wallet_sdk import Vault
from pair import SOURCE,check
if __name__=='__main__':
    check(subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==SOURCE)
    secret=token_urlsafe()
    with TemporaryDirectory() as d:
        start=monotonic()
        a=Vault(Path(d)/'start')
        created=a.create('temp',secret)
        capsule=a.extract('temp')
        original=a.policy('temp')
        del a
        moved=monotonic()
        b=Vault(Path(d)/'restored')
        check(b.restore('other',capsule,secret)['keys']==created['keys'])
        check(b.policy('other')==original)
        done=monotonic()
        print(json.dumps(dict(test='portable local SDK',create_export_s=round(moved-start,3),
                              reopen_restore_s=round(done-moved,3),policy_equal=True,independent_device=False)))
