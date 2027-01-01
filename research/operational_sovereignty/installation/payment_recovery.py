"""Read a certified payment by its native transaction ID in the isolated R3.18 profile.

Run with python3 -IBS. Inputs are local files. Trust the program and checkpoint
digest independently of the history. This reader cannot submit a transaction.
"""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_binding import ARCHIVE, EDITION, checked, digest, need
from wheels import FILENAME, REGISTER, install

# Exact deterministic output of the private #436 installer, from either pinned kit.
DERIVATIVE = '71d3e69b1fc481ad4d132298df444282deb3844a2b9de0379ac273a2b3a2514a'
PROFILES = ('constitutional-test', 'inert-comparison-test')


def check_register(site):
    data = checked(site / 'omega318' / 'review-binding.json', REGISTER)
    reg = json.loads(data)
    need(reg['edition'] == EDITION and reg['archive'] == ARCHIVE and
         reg['decision'] == 'HOLD' and reg['operative'] is False and
         len(reg['clause_bodies']) == reg['clauses'] == 210 and
         len(reg['schedule_bodies']) == reg['schedules'] == 34 and
         len(reg['case_definitions']) == reg['cases'] == 163, 'WRONG_PROFILE')
    return {k: reg[k] for k in ('archive', 'edition', 'clauses', 'schedules', 'cases', 'decision', 'operative')}


def checkpoint(path, pin, profile):
    """Read a pinned five-field checkpoint or an original install_test checkpoint."""
    from cryptogenesis import codec
    raw = codec.loads(checked(path, pin))
    if set(raw) == {'edition', 'archive', 'origins'}:
        need(raw['archive'] == ARCHIVE and set(raw['origins']) == set(PROFILES), 'WRONG_PROFILE')
        entry = raw['origins'][profile]
        need(entry['wheel'] == DERIVATIVE, 'WRONG_BUILD')
        raw = dict(edition=raw['edition'], profile=profile,
                   **{k: entry[k] for k in ('height', 'origin', 'tip')})
    need(set(raw) == {'edition', 'profile', 'height', 'origin', 'tip'} and
         raw['edition'] == EDITION and raw['profile'] == profile and profile in PROFILES and
         type(raw['height']) is int and raw['height'] > 0 and
         all(type(raw[k]) is str and re.fullmatch('[0-9a-f]{96}:[0-9a-f]{96}', raw[k])
             for k in ('origin', 'tip')), 'INVALID_CHECKPOINT')
    return raw


def validate_request(pin, identities, other):
    """Require one origin and consistent prior checkpoints before starting replay."""
    need(identities and len(set(identities)) == len(identities)
         and all(re.fullmatch('[0-9a-f]{64}', key) for key in identities), 'INVALID_TRANSACTION_ID')
    anchors = {pin['height']: pin['tip']}
    for p in other:
        need(all(p[k] == pin[k] for k in ('origin', 'edition', 'profile')) and
             p['height'] <= pin['height'] and anchors.setdefault(p['height'], p['tip']) == p['tip'],
             'CHECKPOINT_CONFLICT')
    return anchors


def trace(folder, pin, identities, other=()):
    """Keep in-memory copies from native commit. No reread of unverified receipt files."""
    from cryptogenesis import codec, wallet_sdk
    from omega318 import opening
    from omega318.exercise import read
    from omega318.model import OperatingLedger

    anchors = validate_request(pin, identities, other)
    envelope = read(folder / 'origin')
    opening.compare_prior(envelope, read(folder / 'opening-prior'))
    ledger = OperatingLedger(envelope, pin['origin'], pin['edition'])
    need(ledger.profile == pin['profile'], 'WRONG_PROFILE')
    found = {}
    wanted = set(identities)
    for h in range(1, pin['height'] + 1):
        row = read(folder / str(h))
        block = row['block']
        receipt = ledger.commit(block)
        need(codec.canonical(row) == codec.canonical(dict(block=block, receipt=receipt, state=ledger.state)),
             'UNVERIFIED_HISTORY')
        if h in anchors:
            need(ledger.tip == anchors[h], 'CHECKPOINT_CONFLICT')
        item, = block['body']['transactions']
        key = wallet_sdk.transaction_id(item)
        if key in wanted:
            record = wallet_sdk.certify([block], key)
            need(key not in found and record['chain_id'] == pin['origin'] and
                 record['height'] == receipt['height'] == h and
                 record['block_id'] == receipt['block_hash'], 'RECEIPT_MISMATCH')
            found[key] = (item['body'], receipt)

    # Do not expose a partial match before verifying the entire requested prefix.
    state = ledger.state['operating']
    results = []
    for key in identities:
        result = dict(id=key, status='UNRESOLVED', permission=False)
        if key in found:
            body, receipt = found[key]
            action, data = body['action'], body['data']
            if action in ('settle', 'discharge'):
                entry = state['effects'][data['effect']]
                claim = state['claims'][data['claim']]
                need(entry['reservation'] == claim['reservation'] and
                     claim['settled'].count(data['effect']) == 1 and
                     entry['height'] == receipt['height'] and
                     codec.canonical(entry['terms']) == codec.canonical(data), 'RECEIPT_MISMATCH')
                result.update(principalStillOwed=claim['principalDue'], remainingFeeRoom=claim['feeRoom'])
            elif action in ('owner', 'delegated'):
                entry = state['payments'][data['ref']]
                need(entry['height'] == receipt['height'] and
                     codec.canonical(entry['data']) == codec.canonical(data), 'RECEIPT_MISMATCH')
            else:
                results.append(dict(result, status='NOT_A_PAYMENT'))
                continue
            result.update(status='VERIFIED_AT_PIN', action=action, terms=data, originalReceipt=receipt)
        results.append(result)
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--wheel', type=Path, required=True)
    p.add_argument('--history', type=Path, required=True)
    p.add_argument('--profile', choices=PROFILES, required=True)
    p.add_argument('--checkpoint', type=Path, required=True)
    p.add_argument('--pin', required=True, help='Independently authenticated SHA-256 of checkpoint file')
    p.add_argument('--compare', nargs=2, metavar=('CHECKPOINT', 'PIN'), action='append', default=[])
    p.add_argument('--id', required=True, action='append', help='Original signed-envelope transaction ID')
    args = p.parse_args()
    os.umask(0o077)
    try:
        need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode, 'USE_ISOLATED_PYTHON')
        data = checked(args.wheel, DERIVATIVE)
        with TemporaryDirectory() as tmp:
            site, count = install(Path(tmp), FILENAME, data)
            reg = check_register(site)
            # Only the verified runtime is added, never the supplied history or a user site.
            sys.path.insert(0, str(site))
            pin = checkpoint(args.checkpoint, args.pin, args.profile)
            others = [checkpoint(Path(path), sha, args.profile) for path, sha in args.compare]
            items = trace(args.history, pin, args.id, others)
        result = dict(profile=reg, checkpoint=pin, items=items, runtime_files=count, wheel=digest(data),
                      permission=False, next='KEEP_EVIDENCE_DO_NOT_RESUBMIT')
        status = 0 if all(r['status'] == 'VERIFIED_AT_PIN' for r in items) else 3
    except Exception as err:
        # Do not echo user-controlled paths, signed payloads or interpreter diagnostics.
        safe = {'CHECKPOINT_CONFLICT', 'INVALID_CHECKPOINT', 'INVALID_TRANSACTION_ID',
                'RECEIPT_MISMATCH', 'WRONG_PROFILE', 'WRONG_BUILD', 'USE_ISOLATED_PYTHON'}
        result = dict(status='HOLD', permission=False, next='PRESERVE_EVIDENCE_REVIEW',
                      code=str(err) if str(err) in safe else 'UNVERIFIED_INPUT_OR_HISTORY')
        status = 3
    print(json.dumps(result, indent=2))
    return status


if __name__ == '__main__':
    raise SystemExit(main())
