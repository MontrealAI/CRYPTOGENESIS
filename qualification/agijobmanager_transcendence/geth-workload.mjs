import assert from 'node:assert/strict';

export function planCapitalization(requiredEscrow, opening, oldAllowance) {
    const balance = BigInt(opening.balances.employer);
    const allowance = BigInt(oldAllowance);
    const supply = BigInt(opening.supply);
    const mint = requiredEscrow > balance ? requiredEscrow - balance : 0n;
    const increase = requiredEscrow > allowance ? requiredEscrow - allowance : 0n;
    const operations = [];
    if (mint > 0n) operations.push({role: 'governor', method: 'mint', amount: mint});
    if (increase > 0n) operations.push({role: 'employer', method: 'increaseAllowance', amount: increase});
    return {
        operations,
        employerBalance: String(balance + mint),
        employerAllowance: String(allowance + increase),
        descriptor: {
            opening_employer_balance_micro_units: Number(balance),
            opening_employer_allowance_micro_units: Number(allowance),
            opening_supply_micro_units: Number(supply),
            required_escrow_micro_units: Number(requiredEscrow),
            governor_mint_to_employer_micro_units: Number(mint),
            employer_increase_manager_allowance_micro_units: Number(increase),
            expected_supply_micro_units: Number(supply + mint),
            additional_roles: [],
            maximum_new_authorization_transactions: operations.length,
        },
    };
}

export async function verifyRetainedWindow(pending, records, {planSha, genesisSha, actions, hashRaw, recovery}) {
    assert.equal(pending.plan_sha256, planSha);
    assert.equal(pending.config_genesis_sha256, genesisSha);
    assert.deepEqual(pending.actions, actions);
    const originalHashes = pending.raw.map(hashRaw);
    if (recovery) {
        assert.deepEqual(originalHashes, recovery.originalHashes);
        assert.deepEqual(await recovery.read(), records);
    } else {
        assert.deepEqual(originalHashes, records.map(record => record.hash));
    }
}
