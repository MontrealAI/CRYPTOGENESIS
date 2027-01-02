import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from common import *
from exercise import run
from concurrent.futures import ThreadPoolExecutor,as_completed
if __name__=='__main__':
    out=Path(sys.argv[1]).resolve()
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as td:
        sites=Path(td);install(sites)
        import necessity.native
        def task(t):
            with tempfile.TemporaryDirectory() as w:
                return run(Path(w),out/t,t,matrix()[t],sites)
        with ThreadPoolExecutor(int(os.getenv('WORKERS','4'))) as pool:
            todo=[pool.submit(task,t) for t in (sys.argv[2:] or matrix())]
            for f in as_completed(todo):print(*f.result(),flush=True)
