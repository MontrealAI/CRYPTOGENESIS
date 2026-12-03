"""Kill an isolated keyless follower after a certified withdrawal and verify durable restart."""
from argparse import ArgumentParser
from gzip import open as gzip_open
from itertools import islice
from multiprocessing import get_context
from pathlib import Path
from signal import SIGKILL, pause

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import MAX_BYTES, canonical, loads
from qualification.checkpoint_sync import Follower, page_name, state_head
from qualification.native_account_expansion import RECORDS_PER_SHARD
from qualification.unified_network import StandardCrypto


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_suffix(directory, first, last):
    for shard in range((first - 1) // RECORDS_PER_SHARD, (last - 1) // RECORDS_PER_SHARD + 1):
        offset = shard * RECORDS_PER_SHARD
        with gzip_open(directory / 'seals' / f'{shard:05d}.jsonl.gz', 'rb') as stream:
            lines = iter(lambda: stream.readline(MAX_BYTES + 2), b'')
            for line in islice(lines, max(first - 1 - offset, 0), min(last - offset, RECORDS_PER_SHARD)):
                require(line.endswith(b'\n') and len(line) <= MAX_BYTES + 1, 'invalid certificate framing')
                yield loads(line[:-1])


def open_follower(args, policy, pin, terminal, floor):
    return Follower(args.destination, wallet.read_json(args.directory / 'genesis.json'), terminal['chain_id'],
                    policy, pin, minimum_height=floor, backend=StandardCrypto(memory_library=str(args.libcrypto)))


def run_until_withdrawal(args, policy, pin, terminal, floor, send):
    bundle = wallet.read_json(args.directory / 'recovery-checkpoint.json')
    manifest = wallet.read_json(args.directory / 'recovery-snapshot/manifest.json')
    fetch = lambda digest: wallet.read_json(args.directory / 'recovery-snapshot/pages' / page_name(digest))
    with open_follower(args, policy, pin, terminal, floor) as follower:
        follower.bootstrap(bundle, manifest, fetch, at_unix=bundle['statement']['issued_at'])
        seal, = read_suffix(args.directory, floor + 1, floor + 1)
        after = follower.apply(seal)
        send.send(after)
        # The parent terminates this isolated process while its SQLite connection is open.
        while True:
            pause()


def run(args):
    terminal = wallet.read_json(args.head)
    pin = wallet.read_json(args.recovery_pin)
    policy = wallet.read_json(args.directory / 'recovery-policy.json')
    plan = wallet.read_json(args.directory / 'continuity.json')
    floor = plan['marks']['recovery']['height']
    withdrawal = plan['actions']['withdrawal']
    require(floor + 1 == withdrawal['height'] < terminal['height'], 'withdrawal must immediately follow the checkpoint')
    args.destination.mkdir(mode=0o700, exist_ok=False)
    context = get_context('spawn')
    receive, send = context.Pipe(duplex=False)
    child = context.Process(target=run_until_withdrawal, args=(args, policy, pin, terminal, floor, send))
    child.start()
    send.close()
    try:
        require(receive.poll(600), 'child did not durably apply the withdrawal')
        persisted = receive.recv()
        require(persisted['height'] == withdrawal['height'], 'child stopped at another height')
        child.kill()
        child.join(20)
        require(child.exitcode == -SIGKILL, 'operating system did not report the intended abrupt death')
    finally:
        if child.is_alive():
            child.kill()
            child.join()
        receive.close()
    with open_follower(args, policy, pin, terminal, floor) as follower:
        require(state_head(follower.ledger) == persisted, 'restart lost the certified withdrawal')
        records = iter(read_suffix(args.directory, withdrawal['height'], terminal['height']))
        prior = next(records)
        require(follower.ledger._state['compute']['receipts'][withdrawal['transaction']]['status'] == 'committed',
                'restart lost the committed payout receipt')
        try:
            follower.apply(prior)
        except ledger.LedgerError as error:
            refusal = str(error)
        else:
            raise ValueError('restarted follower accepted the already committed certificate')
        require(state_head(follower.ledger) == persisted, 'the duplicate certificate changed the durable head')
        for seal in records:
            follower.apply(seal)
        require(state_head(follower.ledger) == terminal, 'restarted follower did not reproduce the pinned terminal head')
        state = follower.ledger._state['compute']
        require(state['jobs']['verification-0']['status'] == 'settled' and state['jobs']['verification-1']['status'] == 'refunded'
                and state['evm'][plan['vault']]['balance'] == 0, 'terminal obligations or vault diverged')
        return {'schema': 'sovereign.populated-follower-interruption.v1', 'checkpoint': plan['marks']['recovery'],
                'terminated_at': persisted, 'signal': 'SIGKILL', 'exit_code': child.exitcode,
                'refused_duplicate_seal': refusal, 'reopened_terminal': terminal, 'terminal_custody': sdk.native_supply(follower.ledger),
                'scope': 'Local keyless process under one administrator, using public data and historical witness validity.'}


if __name__ == '__main__':
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('directory', type=Path)
    ap.add_argument('destination', type=Path, help='new private directory for the public follower state')
    ap.add_argument('--head', type=Path, required=True)
    ap.add_argument('--recovery-pin', type=Path, required=True)
    ap.add_argument('--libcrypto', type=Path, required=True)
    print(canonical(run(ap.parse_args())).decode())
