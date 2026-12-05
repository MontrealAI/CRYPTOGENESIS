"""Replay the physically eligible valueless expiry and reconcile its exact scope, without keys."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from cryptogenesis import wallet
from cryptogenesis.submission import transaction_id
from eth_hash.auto import keccak
from qualification.native_history import NativeHistory, seal_reader
from qualification.public_commerce import pins
from sovereign_compute import evm, prague_temporal_execution


def verify(condition, reason):
    if not condition:
        raise ValueError(reason)


def calldata(signature, *values):
    return keccak(signature.encode())[:4].hex() + ''.join(f'{value:064x}' for value in values)


def read(ledger, address, signature, *values):
    code = ledger.state['compute']['evm'][address]['code']
    result = prague_temporal_execution.query(ledger, 'sponsor-0', address, evm.code_commitment(code),
                                               calldata(signature, *values))
    output = result['output']
    verify(result['outcome'] == 'success' and len(output) % 64 == 0, f'bad query {signature}')
    return tuple(int(output[offset:offset + 64], 16) for offset in range(0, len(output), 64))


def account(ledger, manager, token, expiry_job, approval_job):
    employer = int(evm.native_address(ledger.state['accounts']['sponsor-1']['compute_id']), 16)
    return {
        'escrow': read(ledger, manager, 'lockedEscrow()')[0],
        'agent_bonds': read(ledger, manager, 'lockedAgentBonds()')[0],
        'validator_bonds': read(ledger, manager, 'lockedValidatorBonds()')[0],
        'dispute_bonds': read(ledger, manager, 'lockedDisputeBonds()')[0],
        'employer_token_balance': read(ledger, token, 'balanceOf(address)', employer)[0],
        'manager_token_balance': read(ledger, token, 'balanceOf(address)', int(manager, 16))[0],
        'token_supply': read(ledger, token, 'totalSupply()')[0],
        'expired': bool(read(ledger, manager, 'getJobCore(uint256)', expiry_job)[7]),
        'approval_job_core': read(ledger, manager, 'getJobCore(uint256)', approval_job),
        'approval_job_validation': read(ledger, manager, 'getJobValidation(uint256)', approval_job),
    }


def replay(folder, start_pin, expiry_pin, arm):
    starting, ending = wallet.read_json(start_pin), wallet.read_json(expiry_pin)
    original = wallet.read_json(folder / 'HOLD-START.json')
    physical = wallet.read_json(folder / 'HOLD-COLLECTION-ANCHORS.json')
    filed = wallet.read_json(folder / 'HOLD-FINISH-EXPIRY.json')
    arm_receipt = wallet.read_json(arm)
    verify(starting == original['head'] == arm_receipt['launch_pin'] == physical['head']
           and ending == filed['head'] and starting['height'] == 45 and ending['height'] == 46,
           'unexpected independently retained start or expiry pin')
    anchors = original['holds']
    job, approval = anchors['expiry_job'], anchors['approval_job']
    manager, token = original['addresses']['AGIJobManager'], original['addresses']['MockERC20']
    reader = seal_reader(folder / 'seals')
    verifier = NativeHistory(wallet.read_json(folder / 'genesis.json'), starting['chain_id'], reader, retain_blocks=False)
    try:
        prior, _ = verifier.advance(45, starting['tip'])
        verify(pins(prior) == starting, 'h45 state root does not match frozen launch')
        current, _ = verifier.advance(46, ending['tip'])
        verify(pins(current) == ending, 'h46 state root does not match frozen disposition')
        native = reader(46)['native_block']
        packet, = native['body']['transactions']
        envelope = packet['body']
        action = envelope['payload']
        txid = transaction_id(packet)
        verify(envelope['actor'] == 'sponsor-1' and envelope['kind'] == 'compute' and action['action'] == 'evm_call'
               and action['input']['to'] == manager and action['input']['data'] == calldata('expireJob(uint256)', job),
               'signed intent differs from the original valueless expiry')
        receipt = current.state['compute']['receipts'][txid]
        step = wallet.read_json(folder / 'steps' / '00000046.json')
        verify(step['transaction'] == txid and step['receipt'] == receipt and receipt['status'] == 'committed'
               and receipt['evm']['outcome'] == 'success', 'signed expiry outcome does not match certified receipt')
        timestamp = native['body']['timestamp']
        due = anchors['expiry_cutoff']
        verify(timestamp == filed['timestamp'] == current.state['certified_time']['timestamp']
               and timestamp - due == filed['seconds_after_cutoff'] > 0
               and arm_receipt['same_boot'] is True and arm_receipt['elapsed_ns_before_resume'] >= 3600 * 10**9
               and filed['same_boot_observed_elapsed_ns_before_submission'] >= arm_receipt['elapsed_ns_before_resume']
               and filed['collection_anchor'] == physical['expiry'], 'elapsed or certified eligibility evidence differs')
        first, last = (account(ledger, manager, token, job, approval) for ledger in (prior, current))
        refund = last['employer_token_balance'] - first['employer_token_balance']
        agent_forfeiture = first['agent_bonds'] - last['agent_bonds']
        verify(not first['expired'] and last['expired'] and first['escrow'] - last['escrow'] == 10_000_000
               and last['escrow'] == 100_000_000 and refund == 10_000_000 + agent_forfeiture and agent_forfeiture > 0
               and first['manager_token_balance'] - last['manager_token_balance'] == refund
               and all(first[key] == last[key] for key in ('token_supply', 'validator_bonds', 'dispute_bonds',
                                                         'approval_job_core', 'approval_job_validation')),
               'expiry conservation or untouched one-day hold differs')
        return {'status': 'PASS_KEYLESS_LIVE_EXPIRY_REPLAY', 'start': starting, 'finish': ending,
                'finish_pin_sha256': sha256(expiry_pin.read_bytes()).hexdigest(),
                'certified_transaction': txid, 'certified_unix_seconds': timestamp,
                'certified_seconds_after_cutoff': timestamp - due,
                'same_boot_elapsed_ns_at_operator_start': arm_receipt['elapsed_ns_before_resume'],
                'same_boot_elapsed_ns_before_native_submission': filed['same_boot_observed_elapsed_ns_before_submission'],
                'execution_gas': receipt['evm']['gas_used'], 'native_fee_test': receipt['fee'],
                'expiry_escrow_released_micro_units': first['escrow'] - last['escrow'],
                'forfeited_agent_bond_micro_units': agent_forfeiture, 'employer_credit_micro_units': refund,
                'remaining_approval_escrow_micro_units': last['escrow'], 'token_supply_micro_units': last['token_supply'],
                'approval_hold_unchanged': True, 'approval_cutoff_unix_seconds': anchors['approval_cutoff'],
                'receipts_external_cash': 0, 'scope': 'valueless native history; kernel timing observed on one host'}
    finally:
        verifier.close()


def main():
    cli = ArgumentParser(description=__doc__)
    for name in ('history', 'start-pin', 'expiry-pin', 'arm'):
        cli.add_argument('--' + name, required=True, type=Path)
    args = cli.parse_args()
    print(json.dumps(replay(args.history, args.start_pin, args.expiry_pin, args.arm), indent=2))


if __name__ == '__main__':
    main()
