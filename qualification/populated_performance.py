"""Measure a published populated history against separately retained terminal and witness pins (Linux)."""

from argparse import ArgumentParser, Namespace
from collections import Counter
from gzip import GzipFile
from hashlib import file_digest, sha256
import json
import math
from pathlib import Path
import platform
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from zipfile import ZipFile

from cryptogenesis import sdk, wallet
from cryptogenesis.codec import MAX_BYTES, canonical
from qualification import populated_process_interruption as interruption
from qualification.published_rc_replay import anchored, extract


SAMPLES = 31


def distribution(values):
    ordered = sorted(values)
    return {"n": len(ordered), "min": ordered[0], "median": ordered[math.ceil(len(ordered) / 2) - 1],
            "p95": ordered[math.ceil(len(ordered) * 0.95) - 1], "max": ordered[-1]}


def archive_statistics(archive):
    groups, sizes, kinds = Counter(), [], Counter()
    count_enrolled = 0
    with ZipFile(archive) as package:
        for item in package.infolist():
            if item.is_dir():
                continue
            group = item.filename.split('/', 1)[0]
            groups[group] += item.file_size
            if group != 'seals':
                continue
            with package.open(item) as compressed, GzipFile(fileobj=compressed) as shard:
                while line := shard.readline(MAX_BYTES + 2):
                    if len(line) > MAX_BYTES + 1 or not line.endswith(b'\n'):
                        raise ValueError('invalid certified JSONL frame')
                    sizes.append(len(line) - 1)
                    for tx in json.loads(line)['native_block']['body']['transactions']:
                        body = tx['body']
                        kinds[body['kind']] += 1
                        if body['kind'] == 'sponsor_accounts':
                            count_enrolled += len(body['payload']['accounts'])
    return {"payload_bytes_by_path": dict(groups), "transactions_by_kind": dict(kinds), "newly_enrolled": count_enrolled,
            "canonical_certificate_bytes": distribution(sizes), "total_canonical_certificate_bytes": sum(sizes)}


def wallet_samples(chain, head, enrolled):
    def one(index):
        name = f'member-{index:07d}'
        start = perf_counter_ns()
        proof = sdk.balance_proof(chain, name)
        constructed = perf_counter_ns() - start
        start = perf_counter_ns()
        balance = sdk.verify_balance_proof(proof, chain_id=head['chain_id'], height=head['height'],
                                           tip=head['block_id'], state_root=head['state_root'], account=name)
        verified = perf_counter_ns() - start
        expected = chain._state['accounts'][name]['balance']
        if balance != str(expected):
            raise ValueError('portable balance proof differs from the verified native ledger')
        return {'index': index, 'construction_ns': constructed, 'verification_ns': verified, 'canonical_bytes': len(canonical(proof))}

    if enrolled < SAMPLES:
        raise ValueError('choose a history with enough distinct registered accounts for this sample')
    one(1)  # Discard the first proof for a warmed-process sample.
    observations = [one(1 + (enrolled - 1) * i // (SAMPLES - 1)) for i in range(SAMPLES)]
    return {'observations': observations, **{key: distribution([row[key] for row in observations])
            for key in ('construction_ns', 'verification_ns', 'canonical_bytes')}}


def measure(args):
    if len(args.source) != 40:
        raise ValueError('specify the complete source revision of the archived network')
    with args.archive.open('rb') as archive:
        if file_digest(archive, 'sha256').hexdigest() != args.archive_sha256:
            raise ValueError('archive differs from the separately selected SHA-256')
    with TemporaryDirectory(prefix='sov-population-performance-', dir=args.work) as tmp:
        home = Path(tmp)
        folder = extract(args.archive, home / 'history', args.source)
        head = anchored(args.head, folder / 'head.json')
        pin = anchored(args.recovery_pin, folder / 'recovery-pin.json')
        producer = wallet.read_json(folder / 'certification.json')
        if producer['source'] != args.source or producer['head'] != head:
            raise ValueError('certification report differs from the independently selected source and head')
        facts = archive_statistics(args.archive)
        if (facts['canonical_certificate_bytes']['n'] != head['height'] or facts['newly_enrolled'] + producer['opening_accounts'] != producer['terminal_accounts']):
            raise ValueError('actual certificate and enrollment counts differ from the released population')
        rehearsal = Namespace(directory=folder, destination=home/'observer', head=args.head,
                              recovery_pin=args.recovery_pin, libcrypto=args.libcrypto)
        timings = {}
        result = interruption.run(rehearsal, timings=timings)
        if result != wallet.read_json(folder/'interruption.json'):
            raise ValueError('the interruption outcome differs from the archived independently pinned history')
        policy = wallet.read_json(folder/'recovery-policy.json')
        with interruption.open_follower(rehearsal, policy, pin, head, result['checkpoint']['height']) as follower:
            sample = wallet_samples(follower.ledger, head, facts['newly_enrolled'])
        return {'schema': 'sovereign.populated-performance.v1', 'source': args.source,
                'measurement_revision': check_output(['git','-C',str(Path(__file__).parent),'rev-parse','HEAD'], text=True).strip(),
                'measurement_program_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
                'python': platform.python_version(), 'architecture': platform.machine(),
                'openssl': check_output(['openssl', 'version'], text=True).strip(), 'head': head,
                'archive_bytes': args.archive.stat().st_size, 'archive_sha256': args.archive_sha256,
                'producer_elapsed_ms': producer['elapsed_ms'], 'terminal_accounts': producer['terminal_accounts'],
                'restart': timings, 'wallet': sample, **facts}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--source', required=True)
    parser.add_argument('--archive-sha256', required=True)
    parser.add_argument('--head', type=Path, required=True)
    parser.add_argument('--recovery-pin', type=Path, required=True)
    parser.add_argument('--libcrypto', type=Path, required=True)
    parser.add_argument('--work', type=Path, help='existing directory for freshly extracted public history and a temporary follower')
    print(json.dumps(measure(parser.parse_args()), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
