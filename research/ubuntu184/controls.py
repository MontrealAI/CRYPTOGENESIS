"""Offline historical control readback. Run 'python3 controls.py' from this directory.

W1 files are byte copies from research/workload184 at the pinned source.
w1-manifest.txt was named SHA256SUMS there. Only the two listed JSON
files are checked. github.json projects the public commits, workflow run,
jobs and artifacts API responses. The first and repeat 100 files are the
two non-diagnostic campaign_export JSON lines from job 150644560099,
without the timestamp prefix, encoded as compact sorted Python JSON
with no newline. This matches federation_capacity.fingerprint. The GitHub
archive digests come from API metadata. The archives were not replayed
here. This reader never signs, invokes a node, or emits a ladder score.
"""
import json
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = '95760ca7911686b72756f0875c45143361480c138d444a2b70e00f06d0178e2b'
META = '1312b967a1ee57957e9c7e63c110dce8562f3df72d16d1a869b41fbfdfeb0cda'
FINGERPRINTS = {
    'first': '855a1e78e8e1cdc77bf5e76d486bd665f640acaafe9ecc6129c4f56a53240760',
    'repeat': 'b99bc1cbedae0ff7cb243e5e423250eba141f724ec01e619e34bf57ecc920ccf',
}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(path, digest):
    content = path.read_bytes()
    need(sha256(content).hexdigest() == digest, f'changed evidence {path.name}')
    return content


def w1(measured, matched):
    # Each private L1 observation was shared by both pairings.
    pairs, seen = matched['pairs'], {}
    seeds = ['w1a9', 'w1b7', 'w1c5', 'w1d3']
    arms = ['baseline', 'candidate']
    need(len(pairs) == 8, 'pair count')
    for pair in pairs:
        arm, seed = pair['arm'], pair['seed']
        need(arm in arms and seed in seeds and (arm, seed) not in seen, 'pair identity')
        deltas = pair['principal_deltas']
        need(sum(deltas.values()) == 0 and deltas['worker'] == -deltas['sponsor'] == 20,
             'principal mismatch')
        need([pair[k] for k in ('payments', 'completed_jobs', 'refunded', 'escrow', 'warmup')]
             == [32, 1, 1, 0, 2], 'incorrect control outcomes')
        seen[arm, seed] = pair['schedule_sha256'], deltas, pair['l1_fees_wei']
    for seed in seeds:
        need(seen['baseline', seed] == seen['candidate', seed], 'different paired input')
    summary = {}
    for arm in arms + ['ethereum']:
        row = measured[arm]
        windows, report = row['per_window'], row['resources']
        need(len(windows) == (1 if arm == 'ethereum' else 4), 'window count')
        need(sorted(x['seed'] for x in row['measurements']) == seeds, 'measurement seeds')
        for name, n in [('payments', 128), ('paid', 4), ('refund', 4)]:
            obs = row['latency'][name]
            need(obs['offer_s']['n'] == n and not any(obs[k] for k in ('rejected', 'unresolved', 'late')),
                 'incomplete W1 observations')
        for k in ('cpu_s', 'loopback_tx_bytes', 'disk_delta_bytes', 'wall_ns', 'peak_rss_bytes'):
            total = (max if k == 'peak_rss_bytes' else sum)(w[k] for w in windows)
            need(isclose(total, report[k], rel_tol=0, abs_tol=1e-9), 'resource disagreement ' + k)
        cpu = sum(w['cpu_s'] for w in windows)
        rate = 132 * 3600 / cpu
        need(report['paid_count'] == 132 and isclose(rate, report['paid_per_cpu_hour']),
             'refund, warmup or intermediate step credited')
        summary[arm] = dict(windows=len(windows), historical_cpu_s=round(cpu, 2),
                            historical_paid_per_cpu_hour=round(rate, 2))
    return dict(measured_payments_per_arm=128, paid_jobs_per_arm=4, refunds_per_arm=4,
                shared_l1_seeds=4, paired_rows=len(seen), arms=summary)


def trial(row, pin):
    audit, window = row['duty_audit'], row['duty_window']
    export, checks = row['campaign_export'], row['checks']
    need(all(export[k] == pin[k] for k in ('source', 'tree')) and export['diagnostic'] is False,
         'wrong native control')
    need(row['gate_pass'] is True and len(checks) == 22 and all(v is True for v in checks.values()),
         'incomplete producer checks')
    need(audit['observed_heights'] == list(range(201, 517)) and
         (window['start_after_height'], window['end_height']) == (200, 516), 'common heights')
    roster = sorted(f'seat-{i}' for i in range(100))
    for k in ('scheduled', 'performed', 'common_synchronized'):
        need(sorted(window[k]) == roster, 'full roster missing')
    for k in ('scheduled', 'performed', 'certificate_included'):
        need(sorted(audit['duty_identities'][k]) == sorted(window[k]), 'inconsistent duty identities')
    included = set(window['certificate_included'])
    need(len(included) == len(window['certificate_included']) and included <= set(roster),
         'bad inclusion set')
    elections = audit['verified_elections']
    need([e['epoch'] for e in elections] == list(range(1, 161)), 'incomplete selection sequence')
    for previous, current in zip(elections, elections[1:]):
        need(sorted(previous['incoming']) == sorted(current['outgoing']), 'committee gap')
    # Epoch 3 ends at 202. Each outgoing committee owns two heights.
    duties, included_quorum = Counter(), 0
    for event in elections[2:]:
        outgoing = event['outgoing']
        need(event['height'] == 196 + 2 * event['epoch'] and len(outgoing) == len(set(outgoing)),
             'wrong rotating committee')
        duties.update(outgoing * 2)
        included_quorum += 2 * (2 * len(outgoing) // 3 + 1)
    n = sum(duties.values())
    counts = audit['counts']
    need(sorted(duties) == roster and n == counts['scheduled_duties'] == counts['performed_duties']
         and included_quorum == counts['certificate_included_duties'] and
         counts['without_matching_application_duty'] == 0, 'duty totals')
    need(audit['checkpoint']['height'] == row['keyless_prefix_replay_height'] == 519,
         'short replay')
    return dict(synchronized=len(roster), performed_identities=len(window['performed']),
                certificate_identities=len(included), assigned=n, performed=counts['performed_duties'],
                missed=n-counts['performed_duties'], included=counts['certificate_included_duties'],
                assigned_range=[min(duties.values()), max(duties.values())],
                assigned_without_any_inclusion={s: duties[s] for s in sorted(set(roster) - included)},
                terminal_report_sha256=export['report_sha256'])


def verify(root=HERE / 'historical'):
    meta = json.loads(pinned(root / 'github.json', META))
    run, job = meta['run'], meta['job']
    w1_pin, native_pin = meta['source_pins']
    need(job['run_id'] == run['id'] and run['conclusion'] == job['conclusion'] == 'success'
         and run['head_sha'] == job['head_sha'] == native_pin['source'], 'wrong GitHub run')
    manifest = pinned(root / 'w1-manifest.txt', MANIFEST).decode()
    hashes = {name: digest for digest, name in (line.split('  ', 1) for line in manifest.splitlines())}
    files = [json.loads(pinned(root / name, hashes['./evidence/' + name]))
             for name in ('measurements.json', 'matched.json')]
    controls, tips = {}, []
    for (name, digest), archive in zip(FINGERPRINTS.items(), meta['artifacts'], strict=True):
        need(archive['workflow_run'] == {'id': run['id'], 'head_sha': native_pin['source']},
             'unrelated archive')
        row = json.loads(pinned(root / (name + '-100.json'), digest))
        tips.append(row['duty_audit']['checkpoint'])
        controls[name] = dict(trial(row, native_pin), fingerprint=digest, archive_id=archive['id'],
                              archive_metadata_digest=archive['digest'])
    for key in ('chain_id', 'tip', 'state_root'):
        need(tips[0][key] != tips[1][key], 'reused history ' + key)
    return dict(scope='Historical controls only. Zero ladder observations.',
                verified='W1 published counter arithmetic and pair summaries, 100 terminal log '
                         'fingerprints, assigned duties, participation summaries and distinct chains.',
                limits='GitHub metadata supplies archive digests. No ZIP, certificate, Casper or '
                       'individual vote replay in this check. W1 used different layouts and queues.',
                w1=dict(w1(*files), **w1_pin, manifest_sha256=MANIFEST),
                native100=dict(controls, **native_pin, job_id=job['id'], run_id=run['id']))


if __name__ == '__main__':
    print(json.dumps(verify(), sort_keys=True, indent=2))
