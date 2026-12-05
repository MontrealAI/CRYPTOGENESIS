"""Run the original finisher with an observed, finite local cold-start allowance."""

import os
from pathlib import Path
from time import monotonic, sleep

from cryptogenesis import wallet
from cryptogenesis.ledger import LedgerError
from qualification.unified_network import INTERRUPTED, WORKER_TIMEOUT

import start_live

COLD_START_LIMIT = 480
OBSERVATION = 'r13-cold-start-phase.json'


class ObservedColdPeer(start_live.MeasuredPeer):
    def __init__(self, identity, root, *args, **kwargs):
        self._observation_dir = root / identity
        self._observe('entered_peer_init', 0)
        super().__init__(identity, root, *args, **kwargs)
        self._observe('peer_ready', self.initial_height)

    def _observe(self, phase, height):
        wallet.write_json(self._observation_dir / OBSERVATION,
                          {'phase': phase, 'verified_height': height, 'pid': os.getpid()}, replace=True)

    def _activate(self):
        self._observe('observer_native_store_replayed', self.store.ledger.height)
        super()._activate()
        self._observe('same_signer_native_store_replayed', self.store.ledger.height)

    def _install(self, seal, source, *, durable=False, advanced=None):
        super()._install(seal, source, durable=durable, advanced=advanced)
        if durable:
            self._observe('sustained_certificate_replay', self.ledger.height)


class ObservedColdNetwork(start_live.RestartableLiveNetwork):
    peer_type = ObservedColdPeer

    def _phase_snapshot(self):
        observations = {}
        for name, process in self.members.items():
            path = self.root / name / OBSERVATION
            row = wallet.read_json(path) if path.exists() else None
            if row is not None and row['pid'] == process.pid:
                observations[name] = {'phase': row['phase'], 'verified_height': row['verified_height']}
        return observations

    def _wait(self, predicate, reason):
        if reason != 'independent live peer startup':
            return super()._wait(predicate, reason)
        began = monotonic()
        extended = False
        while monotonic() - began < COLD_START_LIMIT:
            for identity, process in self.members.items():
                if process.exitcode not in (None, INTERRUPTED):
                    raise LedgerError(f'peer {identity} exited at {reason} with status {process.exitcode}')
            value = predicate()
            if value:
                print('cold startup ready after', round(monotonic() - began, 3), 'seconds:', self._phase_snapshot(),
                      flush=True)
                return value
            if not extended and monotonic() - began >= WORKER_TIMEOUT:
                observed = self._phase_snapshot()
                start_live.ensure(len(observed) == len(self.members) and all(row['phase'] != 'entered_peer_init'
                                                                            for row in observed.values()),
                                  'cold-start extension refused without per-peer verified progress')
                print('original startup deadline observed replay progress:', observed, flush=True)
                extended = True
            sleep(0.06)
        raise LedgerError('observed local cold replay exceeded the 480-second startup cap')


if __name__ == '__main__':
    start_live.RestartableLiveNetwork = ObservedColdNetwork
    start_live.main()
