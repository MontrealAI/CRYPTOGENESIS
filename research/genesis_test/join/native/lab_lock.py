"""Linux lab only. Serialize large fixture runs. No effect on browser enrollment."""
from pathlib import Path
import fcntl, os, tempfile
from contextlib import contextmanager

@contextmanager
def lab_slot():
    name=Path(tempfile.gettempdir())/('join1-lab-'+str(os.getuid())+'.lock')
    flags=os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW
    with os.fdopen(os.open(name,flags,0o600),'r+') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Another local fixture is active. Run the suites sequentially.') from None
        yield
