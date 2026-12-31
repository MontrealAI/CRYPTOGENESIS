"""Retry only an isolated worker launch timeout at an unchanged authenticated prefix."""
from subprocess import TimeoutExpired
import sys
from sovereign_compute.isolated_vm import WorkerUnavailable

def advance(history, height, tip):
    checkpoint = history.ledger.height, history.ledger.tip, history.ledger.state_commitment()
    for attempt in range(4):
        try:
            return history.advance(height, tip)
        except WorkerUnavailable as error:
            if not isinstance(error.__cause__, TimeoutExpired) or attempt == 3:
                raise
            if checkpoint != (history.ledger.height, history.ledger.tip, history.ledger.state_commitment()):
                raise RuntimeError("observer changed state on timeout") from error
            print(f"H{height} worker timeout on attempt {attempt+1}, repeating keyless verification", file=sys.stderr)
