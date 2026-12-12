"""Read-only 250-stage screen and isolated public-proof reconstruction control.

No forecast executes code. Neither operation starts a validator or grants admission.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

CAP = 335_544_320
PAIR = 20_397
WHEEL = 'db8a34407a9e328d25c523f71d921d855b333d4685735df689ce4b0be89e52cc'
SOURCE = '9e5fe88ef4977fe3cb54f4708eed7f3b4b41533e'
TREE = '570e9654cee342a214a0eb1c9beb7fea059ccf9c'
SMOKE = '638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0'
FORECAST = 'c6758e494560f2a2276d82b13cb8667c03672d5930187bc4549dc97653b80518'
DRAW = '2953672c507e860b450fc2355dc47ca636324b7dd4c2c8f2bfbd14179c8b98e3'
SIZES = 'f01d3094c5b6379e900a3a78772c72cfeb5c2cf13cae8a315f07a43ae17463ba'
SUMMARY = '7040436475efab77a3f93bd4ae3e9df736799233f862b515fc7db981e4a0a01d'
STAGE_PLAN = '60bb051518af2d12a374e8defa3996743b8ae21640eaaec0ff6d631aa5f294a6'


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned_archive(stream, expected):
    require(hashlib.file_digest(stream, 'sha256').hexdigest() == expected, 'archive SHA-256')
    stream.seek(0)
    return ZipFile(stream)


def schedule(draw, sizes, plan):
    n, epochs = plan['operators'], plan['epochs']
    roles = {f'seat-{i}' for i in range(n)}
    rows = draw['rotations']
    require(draw['eligible'] == sorted(roles) and not draw['missing'] and
            len(rows) == draw['last_epoch'] == epochs and draw['disjoint_required'] and
            draw['disjoint'] and rows[0]['height'] == plan['handoff'] - 3
            and rows[1]['height'] == plan['handoff'] == plan['start']-4 and
            len(sizes) == rows[-1]['height'] == plan['end'] == plan['terminal']-3,
            'stage coverage')
    prior = sorted(f'seat-{i}' for i in range(4))
    remaining = roles.copy()
    assignments = Counter()
    elections = {}
    last = 0
    for epoch, row in enumerate(rows, 1):
        height = row['height']
        incoming = row['incoming']
        require(row['epoch'] == epoch and height > last and row['outgoing'] == prior and
                sorted(set(incoming)) == incoming and set(incoming) <= roles and
                len(incoming) == (4 if epoch == 2 else 5), 'election continuity')
        if epoch == 2:
            require(set(prior).isdisjoint(incoming), 'handoff overlap')
        if epoch >= 2:
            require(len(remaining.intersection(incoming)) == min(len(remaining), len(incoming)),
                    'coverage rule')
            remaining.difference_update(incoming)
        if epoch >= 3:
            require(height == plan['start'] + 1 + 2*(epoch-3), 'shortened schedule')
            assignments.update(prior * 2)
        elections[height] = len(incoming)
        prior, last = incoming, height
    require(set(assignments) == roles and sum(assignments.values()) == plan['scheduled'],
            'unassigned role or incorrect duty count')
    # Forecast quantities only. Live authority must come from replayed parents.
    current = 4
    for height, row in enumerate(sizes, 1):
        h, intent, consensus, body = row
        require(all(type(x) is int and x >= 0 for x in row) and h == height and body > 0
                and consensus == 1 + 3 * (2 * current // 3 + 1), 'parent quorum or position')
        current = elections.get(height, current)
    return [min(assignments.values()), max(assignments.values())]


def forecast(path):
    with path.open('rb') as raw, pinned_archive(raw, FORECAST) as z:
        def take(name, pin):
            data = z.read('250/' + name + '.json')
            require(digest(data) == pin, 'changed historical input')
            return json.loads(data)
        draw = take('rotation-preflight', DRAW)
        sizes = take('size-inputs', SIZES)
        report = take('summary', SUMMARY)
    plan = report['plan']
    require(plan['operators'] == 250 and report['source'] == SOURCE and report['tree'] == TREE
            and report['reservation_bytes'] == CAP and report['pair_bytes'] == PAIR
            and report['draw_sha256'] == DRAW and report['size_sha256'] == SIZES
            and report['paid_standby'] and not report['admission'], 'stage or source drift')
    duties = schedule(draw, sizes, plan)
    require(duties == report['duty_range'], 'duty assignment range')
    values = {}
    for copies in (1, 2):
        total = 0
        breach = None
        for height, intents, rounds, body in sizes:
            total += PAIR * (intents+rounds) + copies * body
            if total > CAP and breach is None:
                breach = height
        values[str(copies)] = dict(projected_bytes=total, excess_bytes=max(0, total-CAP),
                                   first_projected_excess_height=breach)
    require(values['1']['projected_bytes'] == report['proof_estimate_bytes'] and
            values['1']['excess_bytes'] == report['projected_excess_bytes'], 'forecast mismatch')
    return dict(stage=plan, duty_range=duties, budget_bytes=CAP, source=SOURCE, tree=TREE,
                intent_pairs=sum(r[1] for r in sizes), minimum_consensus_pairs=sum(r[2] for r in sizes),
                signature_pair_bytes=sum((r[1]+r[2])*PAIR for r in sizes),
                transaction_bytes_once=sum(r[3] for r in sizes), by_transaction_copies=values,
                forecast_sha256=FORECAST, original_draw_sha256=DRAW, size_sha256=SIZES,
                missing=['all signed subsets and page indexes', 'remaining manifest fields',
                         'terminal lifecycle heights', 'live custody, fault and resource receipts'],
                retention='HOLD', dispatch=False, verified_live_duties=0)


def distinct_files_bytes(root):
    """Report allocated data blocks separately from registered content-byte limits."""
    total, seen = 0, set()
    for p in root.rglob('*'):
        require(not p.is_symlink(), 'indirect storage')
        if p.is_file():
            st = p.stat()
            key = (st.st_dev, st.st_ino)
            if key not in seen:
                total += st.st_blocks * 512
                seen.add(key)
    return total


def audit_pool(pool, genesis, checkpoints, expected_rows, expected_tip):
    """Post-stop storage audit only. Supply externally authenticated commitments.

    Rebuild the allocation ledger and verify every retained alternative against
    the same authenticated parent. Never move to the next height on a minority fork.
    """
    from cryptogenesis.codec import MAX_BYTES, canonical
    from cryptogenesis.research_storage import read_bounded
    from qualification import proof_components as pages, public_retention_profile as profile
    from qualification.consensus_scale_ramp import checkpoint
    from qualification.unified_network import verify_certified
    from qualification.unified_rules import StandardNativeLedger

    require(not pool.is_symlink() and not any(p.is_symlink() for p in pool.rglob('*')), 'indirect pool')
    require(genesis['native_asset']['symbol'] == 'TEST' and 'financial_authority' not in genesis,
            'wrong asset or financial history')
    parent = StandardNativeLedger(genesis)
    require(parent.committee_test and pages.PAIR_BYTES == PAIR, 'committee profile or signature width')
    result = profile.measure(pool, parent.chain_id, checkpoints, CAP)
    require(result['checkpoints'] == expected_rows, 'incomplete subset counts or byte trace')
    manifests = defaultdict(list)
    for path in (pool/'manifests').iterdir():
        raw = read_bounded(path, MAX_BYTES+1)
        require(path.name == digest(raw)+'.bin' and raw.endswith(b'\n'), 'manifest digest')
        manifests[json.loads(raw)['anchor']['height']].append(path)
    require(sorted(manifests) == list(range(1, len(checkpoints)+1)), 'missing or extra heights')
    wire = hashlib.sha256()
    for height, row in enumerate(checkpoints, 1):
        anchor = pages.anchor(parent)
        require(len(manifests[height]) == expected_rows[height-1][1], 'missing observed subset')
        for path in sorted(manifests[height]):
            raw = read_bounded(path, MAX_BYTES+1)[:-1]
            def fetch(key, size):
                return pages.read_page(pool, key, size)
            record = pages.reconstruct(raw, fetch, 'seal', anchor)
            rebuilt = pages.prepare(record, 'seal', anchor)
            require(canonical(rebuilt.manifest) == raw and
                    all(fetch(k, len(v)) == v for k, v in rebuilt.pages.items()), 'lossy restoration')
            seal = record['seal']
            require(seal['candidates'] == [seal['native_block']['body']], 'different retained proposal')
            child = verify_certified(parent, seal)
            require(checkpoint(child) == row['checkpoint'], 'certificate or state diverged')
            wire.update(bytes.fromhex(path.stem))
        parent = child
    require(checkpoint(parent) == expected_tip, 'incomplete replay')
    return dict(heights=parent.height, manifests=sum(map(len, manifests.values())),
                manifest_digest_chain=wire.hexdigest(), unique_content_bytes=result['reserved_bytes'],
                allocated_file_bytes=distinct_files_bytes(pool), keyless=True)


def compact(raw):
    """Research-only manifest projection. Original root and all references survive."""
    from cryptogenesis.codec import canonical, loads
    doc = loads(raw[:-1])
    require(canonical(doc)+b'\n' == raw, 'noncanonical manifest')
    seal = doc['value']['seal']
    require(seal.pop('candidates') == [seal['native_block']['body']], 'candidate differs')
    return b'Q1' + canonical(doc)


def expand(encoded, expected):
    from cryptogenesis.codec import canonical, loads
    from qualification import proof_components as pages
    require(encoded[:2] == b'Q1', 'wrong compact record')
    doc = loads(encoded[2:])
    seal = doc['value']['seal']
    require('candidates' not in seal, 'duplicate projection')
    seal['candidates'] = [seal['native_block']['body']]
    raw = canonical(doc)+b'\n'
    require(digest(raw) == expected, 'manifest reconstruction mismatch')
    pages.parse_manifest(raw[:-1], 'seal', doc['anchor'])
    return raw


def receipts(read, limits, report):
    """Reconcile retained observations. Require an independent anchor for live use."""
    aggregate = hashlib.sha256()

    def take(name):
        data = read(name)
        aggregate.update(hashlib.sha256(data).digest())
        return data

    profile = json.loads(take('profile-summary.json'))
    before, after = (take('kernel-'+cut+'.txt').split() for cut in ('start', 'end'))
    require(before[0] == after[0] == b'oom_kill' and len(before) == len(after) == 2 and
            int(after[1])-int(before[1]) == limits['kernel_oom_kills'], 'OOM record')
    require(profile['return_code'] == 0 and profile['elapsed_s'] > 0 and
            0 < profile['child_cpu_seconds']/profile['elapsed_s'] <= limits['max_average_cpu_cores']
            and 0 < profile['peak_sampled_process_pss_kib'] <= limits['peak_pss_kib']
            and profile['workspace_disk_floor_hit'] is False
            and profile['workspace_free_bytes_minimum_sampled'] >= limits['minimum_workspace_free_bytes']
            and digest(take('native/report.json')) == profile['campaign_stdout_sha256'], 'profile limits')
    samples = take('native/local-runtime-samples.jsonl').splitlines()
    for raw, block in zip(samples, report['blocks'], strict=True):
        sample = json.loads(raw)
        require(sample['tip'] == block['checkpoint']['tip']
                and sample['height'] == block['height']
                and 0 <= sample['submission_to_retention_ms'] == block['submission_to_retention_ms']
                <= limits['max_offer_to_retention_ms'], 'retention latency')
    cold = json.loads(take('native/cold-proof-recovery.json'))
    parked = json.loads(take('native/parked-restart.json'))
    window = report['duty_coverage']
    require(cold['corrupt_proof_refused'] is True and cold['refetched_seals'] == 2
            and cold['returning_role'] != cold['unavailable_provider']
            and 0 < cold['recovery_ms'] <= limits['max_cold_proof_recovery_ms']
            and cold['checkpoint'] == report['blocks'][window['start_after_height']-1]['checkpoint'],
            'cold recovery')
    require(parked['store_reused'] is True and parked['signing_keys_loaded'] is False
            and parked['wallet_calls'] == 0 and parked['height'] == window['end_height']
            and parked['tip'] == report['blocks'][window['end_height']-1]['checkpoint']['tip'],
            'parked restart')
    commands = json.loads(take('native/retirement-commands.json'))
    refusals = json.loads(take('native/observed-refusals.json'))
    require(len(commands) == len({c['pid'] for c in commands}) == 3 and all(
            c['exit_code'] == 1 and 0 < c['elapsed_us'] <= limits['max_retirement_command_us']
            for c in commands) and all(refusals[label]['exit_code'] == 1 and
            'certified retirement' in refusals[label]['diagnostic'] for label in
            ('offline retirement imported', 'restart after durable retirement',
             'full cold replay after OFFLINE exit')), 'retirement refusal')
    return aggregate.hexdigest()


def control(archive, work):
    """One authenticated historical export. Build fresh local copies only."""
    from qualification import proof_components as pages
    from qualification.shared_proof_reservation import SharedProofReservation, pair_layout
    from qualification.public_retention_profile import measure

    with archive.open('rb') as source, pinned_archive(source, SMOKE) as z:
        plan = z.read('smoke/stage-plan.json')
        require(digest(plan) == STAGE_PLAN and json.loads(plan)['runtime']['public_proof_reservation_bytes'] == CAP,
                'registered profile drift')
        get = lambda name: z.read('smoke/native/'+name)
        genesis = json.loads(get('genesis.json'))
        report = json.loads(get('report.json'))
        expected = json.loads(get('terminal-checkpoint.json'))
        live = json.loads(get('public-retention.json'))
        receipt_hash = receipts(lambda f:z.read('smoke/'+f), json.loads(plan)['limits'], report)
        require((report['source'], report['tree']) == (SOURCE, TREE) and report['peer_instances'] == 7
                and len(report['blocks']) == expected['height'] == 47, 'wrong archive')
        pool = work/'pool'
        pool.mkdir(mode=0o700)
        SharedProofReservation.create(pool, CAP)
        encoded_bytes = manifest_bytes = wire_pages = raw_pairs = index_bytes = 0
        with closing(SharedProofReservation(pool, CAP)) as writer:
            for height, row in enumerate(report['blocks'], 1):
                prefix = f'seals/{height:08d}/'
                raw = get(prefix+'manifest.json')
                manifest = json.loads(raw)
                encoded = compact(raw)
                require(expand(encoded, digest(raw)) == raw, 'manifest roundtrip')
                manifest_bytes += len(raw)
                encoded_bytes += len(encoded)
                inventory = {part['id']:get(prefix+'parts/'+part['id']+'.bin')
                             for part in manifest['parts']}
                wire_pages += sum(map(len, inventory.values()))
                prepared = pages.Prepared(manifest, inventory)
                require(prepared.wire_bytes == row['proof_wire_bytes'], 'wrong size')
                pairs, indexes = pair_layout(prepared)
                raw_pairs += sum(map(len, pairs.values()))
                index_bytes += sum(map(len, indexes.values()))
                for k, v in inventory.items():
                    require(digest(v) == k, 'page digest mismatch')
                target = work/'primary'/str(height)
                writer.publish(target, prepared)
                # An idempotent second writer must not double the charged bytes.
                writer.publish(work/'second'/str(height), prepared)
        rows = measure(pool, expected['chain_id'], report['blocks'], CAP)
        require(rows['reserved_bytes'] == manifest_bytes + raw_pairs + index_bytes and
                rows['reserved_bytes'] <= live['reserved_bytes'], 'unaccounted storage')
        # Simulate loss at the last height on our disposable mirror.
        # No operator directory or signer journal is opened.
        link = min((work/'primary'/'47'/'parts').glob('*.bin'))
        victim = pool/link.name
        size = victim.stat().st_size
        victim.unlink()
        try:
            measure(pool, expected['chain_id'], report['blocks'], CAP)
        except FileNotFoundError:
            pass
        else:
            raise ValueError('absent pair accepted')
        victim.write_bytes(bytes(size))
        try:
            measure(pool, expected['chain_id'], report['blocks'], CAP)
        except ValueError:
            pass
        else:
            raise ValueError('substituted pair accepted')
        # Restore solely from the authenticated ZIP. Re-form the public pair
        # from the full page. No reads from either linked operator mirror.
        prefix = 'seals/00000047/'
        manifest = json.loads(get(prefix+'manifest.json'))
        alternate = {p['id']:get(prefix+'parts/'+p['id']+'.bin') for p in manifest['parts']}
        pair = pair_layout(pages.Prepared(manifest, alternate))[0][victim.stem]
        require(digest(pair) == victim.stem and len(pair) == size, 'alternate mismatch')
        victim.write_bytes(pair)
        verified = audit_pool(pool, genesis, report['blocks'], rows['checkpoints'], expected)
        return dict(zip_sha256=SMOKE, wheel=WHEEL, source=SOURCE, receipts_sha256=receipt_hash,
                    scope='historical seven, exported subset at each height, reconstructed in private scratch',
                    primary_pair_missing_refused=True, substituted_pair_refused=True,
                    recovered_from_original_zip=True, duplicate_writer_no_new_charge=True,
                    recovered_pair_bytes=size, original_all_subsets_bytes=live['reserved_bytes'],
                    original_manifest_count=sum(row[1] for row in live['checkpoints']),
                    exported_page_bytes=wire_pages, pair_bytes=raw_pairs, index_bytes=index_bytes,
                    manifest_bytes=manifest_bytes, candidate_manifest_bytes=encoded_bytes,
                    candidate_reversible_saving_bytes=manifest_bytes-encoded_bytes,
                    candidate_promoted=False, live_credit=0, **verified)


def stage250(pool, native, forecast_path, limits, expected_tip, trace_sha256, manifests_sha256,
             draw_sha256, receipts_sha256):
    """Storage and duty checker only. Inputs must be independently anchored.

    Only call on a stopped exported stage with every originally observed public
    manifest and byte ledger, never a newly synthesized single-subset mirror.
    A future candidate must separately qualify live operation and custody.
    """
    require(digest(limits.read_bytes()) == STAGE_PLAN, 'stage limit substitution')
    prior = forecast(forecast_path)
    live_draw = (native/'rotation-preflight.json').read_bytes()
    require(digest(live_draw) == draw_sha256, 'unanchored run schedule')
    with forecast_path.open('rb') as raw, pinned_archive(raw, FORECAST) as z:
        sizes = json.loads(z.read('250/size-inputs.json'))
    duty_range = schedule(json.loads(live_draw), sizes, prior['stage'])
    report = json.loads((native/'report.json').read_bytes())
    require(report['peer_instances'] == prior['stage']['operators'] == 250
            and report['checkpoint'] == expected_tip and expected_tip['height'] == prior['stage']['terminal'] == 819
            and report['shared_certified_proof_reservation_bytes'] == prior['budget_bytes'] == CAP
            and report['shared_public_proofs'] is True and report['keyless_replay'] is True
            and report['shared_refetchable_proof_cache_slots'] == 512, 'wrong stage')
    require(receipts(lambda f:(native.parent/f).read_bytes(), json.loads(limits.read_bytes())['limits'],
                     report) == receipts_sha256, 'substituted observations')
    raw = (native/'public-retention.json').read_bytes()
    require(digest(raw) == trace_sha256, 'unanchored subset inventory')
    trace = json.loads(raw)
    require(trace['campaign_body_completed'] is True and trace['chain_id'] == expected_tip['chain_id']
            and trace['tip'] == expected_tip['tip'] and trace['capacity_bytes'] == CAP
            and trace['reserved_bytes'] == trace['checkpoints'][-1][-1] <= CAP, 'incomplete inventory')
    path = Path(__file__).resolve().parents[1]/'sovereign.py'
    require(digest(path.read_bytes()) == 'eb3f784d88de6e8a32beb85045212dda7471c0150fadb162acbb8499cb0ed204',
            'inherited replay source drift')
    import importlib.util
    spec = importlib.util.spec_from_file_location('historical_reader', path)
    reader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reader)
    audit = reader.replay(native, 250, 501, 816, 160)
    require(audit['terminal'] == expected_tip and audit['all_performed']
            and audit['totals']['assigned'] == audit['totals']['performed'] == prior['stage']['scheduled'] == 1578,
            'duty window')
    measured = audit_pool(pool, json.loads((native/'genesis.json').read_bytes()),
                          report['blocks'], trace['checkpoints'], expected_tip)
    require(measured['manifest_digest_chain'] == manifests_sha256, 'altered manifest set')
    return dict(storage=measured, duties=audit['totals'], duty_range=duty_range,
                dispatch=False, admission=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('forecast', type=Path)
    parser.add_argument('--smoke', type=Path)
    parser.add_argument('--stopped-250', nargs=3, type=Path, metavar=('NATIVE', 'POOL', 'LIMITS'))
    parser.add_argument('--anchors', type=Path,
                        help='trusted terminal, trace, manifest and pre-start schedule commitments')
    args = parser.parse_args()
    if bool(args.stopped_250) != bool(args.anchors) or (args.anchors and not args.smoke):
        parser.error('--stopped-250 requires --anchors and --smoke for the pinned wheel')
    result = {'registered_250': forecast(args.forecast)}
    if args.smoke:
        require(sys.flags.isolated and __debug__, 'use python3 -I without optimization')
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            with args.smoke.open('rb') as source, pinned_archive(source, SMOKE) as z:
                wheel = work/'installed.whl'
                wheel.write_bytes(z.read('cryptogenesis_omega-1.1.0-py3-none-any.whl'))
            with wheel.open('rb') as stream, pinned_archive(stream, WHEEL) as whl:
                whl.extractall(work/'runtime')
            sys.path.insert(0, str(work/'runtime'))
            if args.stopped_250:
                native, pool, limits = args.stopped_250
                anchors = json.loads(args.anchors.read_bytes())
                result['stopped_250'] = stage250(pool, native, args.forecast, limits, **anchors)
            else:
                result['control'] = control(args.smoke, work)
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
