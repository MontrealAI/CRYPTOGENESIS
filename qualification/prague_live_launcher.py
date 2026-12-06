"""Select a bounded local Prague worker launcher for one operator process."""

from contextlib import ExitStack, contextmanager
import logging
from pathlib import Path
from subprocess import Popen, TimeoutExpired
import sys
from threading import BoundedSemaphore, Lock

from sovereign_compute import prague_state_execution as issued


MAX_WORKERS = 8
_BINDING = Lock()
_LOG = logging.getLogger(__name__)


class _Worker:
    """Hold a launch reservation until the broker has observed process exit."""

    def __init__(self, process, capacity):
        self.process = process
        self.capacity = capacity

    def wait(self, timeout=None):
        code = self.process.wait(timeout=timeout)
        if self.capacity is not None:
            self.capacity.release()
            self.capacity = None
        return code

    def poll(self):
        try:
            return self.wait(timeout=0)
        except TimeoutExpired:
            return None

    def kill(self):
        self.process.kill()


class _Launcher:
    def __init__(self, supervisor, workers):
        self.supervisor = supervisor
        self.capacity = BoundedSemaphore(workers)
        self.reported_fallback = False

    def __call__(self, *args, **options):
        if not self.capacity.acquire(blocking=False):
            raise OSError("Prague operator worker capacity unavailable")
        try:
            if self.supervisor is not None:
                try:
                    process = self.supervisor.start_guest(*args, **options)
                except OSError:
                    if not self.reported_fallback:
                        _LOG.warning("Prague supervisor could not launch a child. Using the stock worker.")
                        self.reported_fallback = True
                else:
                    return _Worker(process, self.capacity)
            return _Worker(Popen(*args, **options), self.capacity)
        except BaseException:
            self.capacity.release()
            raise


@contextmanager
def operator_launcher(workers):
    """Bind the certified adapter's existing launch reference for this service."""
    if type(workers) is not int or not 1 <= workers <= MAX_WORKERS:
        raise ValueError("Prague operator worker count must be between 1 and 8")
    if not _BINDING.acquire(blocking=False):
        raise ValueError("a Prague operator launcher is already active")
    with ExitStack() as stack:
        stack.callback(_BINDING.release)
        if issued.Popen is not Popen:
            raise ValueError("the Prague adapter already uses a different worker launcher")
        supervisor = None
        if sys.platform == "linux":
            from .prague_worker_supervisor import PragueWorkerSupervisor

            source = Path(issued.__file__).resolve().parents[1]
            try:
                supervisor = stack.enter_context(PragueWorkerSupervisor(
                    source, specification=issued.specification(), dependencies=issued.dependencies(), workers=workers,
                ))
            except OSError:
                _LOG.warning("Prague supervisor could not start. Using bounded stock workers.")
        else:
            _LOG.warning("Prague supervision requires Linux. Using bounded stock workers.")
        # The deployed V5 adapter fingerprints its exact source. Bind its
        # launcher before opening peer threads or replaying retained state.
        issued.Popen = _Launcher(supervisor, workers)
        stack.callback(setattr, issued, "Popen", Popen)
        yield
