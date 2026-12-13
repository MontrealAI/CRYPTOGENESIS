"""Explicit, unregistered TEST launcher for the measured worker implementation.

The production controller never imports this module. In a separate rehearsal,
enter trial() OUTSIDE exact_io.producer(...). All its admission and plan
checks run before a pool can be created. No change to the independent reader.
"""
from contextlib import contextmanager
import gc
from pathlib import Path
from subprocess import PIPE, Popen
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import first_join
import fast_public


def pool_type(campaign):
    class TrialPool(campaign.OperatorPool):
        def __init__(self):
            self.server=Popen([sys.executable,"-IB",str(Path(__file__).resolve()),"worker"],
                              stdin=PIPE,stdout=PIPE,text=True)
    return TrialPool


@contextmanager
def trial():
    fast_public.require(sys.flags.isolated and __debug__, "isolated TEST required")
    with patch.object(first_join,"pool_type",pool_type):
        yield


def serve():
    from qualification import component_worker_pool
    first_join.cc.ComponentBlockStore=first_join.JoinStore
    first_join.component_operator.ObservedComponentNode=first_join.JoinNode
    module=fast_public.compile_local()
    with fast_public.installed(module):
        gc.disable()
        gc.freeze()
        component_worker_pool.serve()


if __name__=="__main__":
    fast_public.require(sys.argv[1:]==["worker"] and sys.flags.isolated and __debug__,
                        "isolated TEST worker only")
    serve()
