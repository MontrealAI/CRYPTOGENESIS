"""Use a single persistent owner-only directory per control location.
Loss of this directory requires journal and validator reconciliation first.
Do not allocate a new directory for a second run on the same floor.
"""
import os
import stat
from pathlib import Path
from cryptogenesis.codec import canonical
from fresh_h45_provider import H3, digest, pin
from fresh_h45_receipts import need

ALLOWED = {"controller":{"run","resume","sponsor","admit-4","admit-5"},
           "owner":{"renew","sponsor","registration","payment"}}


def journal(directory, role, run, decision):
    path = Path(directory)
    need(role in ALLOWED and pin(run) and pin(decision) and path.is_absolute()
         and path.resolve(strict=True)==path)
    original = path.stat()
    need(stat.S_ISDIR(original.st_mode) and stat.S_IMODE(original.st_mode)==0o700
         and original.st_uid==os.geteuid())

    def claim(actual_run, phase, reference):
        need(actual_run==run and phase in ALLOWED[role] and pin(reference))
        # Sponsor and admissions are unique even across rotated run identifiers.
        key = run if phase in ("run","renew") else digest({"floor":H3,"nonce":1})
        name = f"fresh-{role}-{phase}-{key}.claim"
        data = canonical(dict(role=role,phase=phase,run=run,decision=decision,
                              floor=H3,reference=reference))+b"\n"
        d = os.open(path,os.O_DIRECTORY|os.O_NOFOLLOW|os.O_RDONLY|os.O_CLOEXEC)
        try:
            st = os.fstat(d)
            need(os.path.samestat(original,st) and st.st_uid==os.geteuid()
                 and stat.S_IMODE(st.st_mode)==0o700)
            fd = os.open(name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,
                         0o600,dir_fd=d)
            with os.fdopen(fd,"wb") as f:
                need(f.write(data)==len(data))
                f.flush()
                os.fsync(f.fileno())
            os.fsync(d)
            return True
        finally:
            os.close(d)
    return claim
