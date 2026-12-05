/** Verify economic effects from Geth receipts already reproduced by an empty-store import. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, readdir } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join, resolve } from 'node:path';

const [ethersRoot, evidence, trustedPlan, trustedTerminal, trustedArchive] = process.argv.slice(2);
assert.match(trustedPlan, /^[0-9a-f]{64}$/);
assert.match(trustedTerminal, /^0x[0-9a-f]{64}$/);
assert.match(trustedArchive, /^[0-9a-f]{64}$/);
const { Interface } = createRequire(import.meta.url)(resolve(ethersRoot));
const erc20 = new Interface(['event Transfer(address indexed from,address indexed to,uint256 value)']);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const read = async name => JSON.parse(await readFile(join(evidence, name)));
const verified = await read('restore-receipt.json');
const executed = await read('receipt.json');
const opening = await read('opening.json');
const phases = ['opening', 'funded', 'terminal'];
const checkpoints = {};
for (const phase of phases) {
    const path = phase + '-checkpoint.json';
    const raw = await readFile(join(evidence, path));
    assert.equal(sha(raw), verified.checkpoint_sha256[phase]);
    checkpoints[phase] = JSON.parse(raw);
}
assert.equal(sha(await readFile(join(evidence, 'history.rlp'))), trustedArchive);
assert.equal(verified.status, 'PASS_FRESH_GETH_HISTORY_REPLAY');
assert.equal(verified.plan_sha256, trustedPlan);
assert.equal(executed.terminal.hash, trustedTerminal);
assert.equal(verified.terminal.hash, trustedTerminal);
assert.equal(checkpoints.terminal.anchor.hash, trustedTerminal);

const addresses = {...opening.roles, manager: opening.manager};
const accountByAddress = Object.fromEntries(Object.entries(addresses).map(([role, addr]) => [addr.toLowerCase(), role]));
const ledger = Object.fromEntries(Object.entries(checkpoints.opening.balances).map(([role, amount]) => [role, BigInt(amount)]));
const partitions = {lockedEscrow: 0n, lockedAgentBonds: 0n, lockedValidatorBonds: 0n, lockedDisputeBonds: 0n, lockedClaims: 0n};
const jobs = new Map();
const reviewers = ['reviewer1', 'reviewer2', 'reviewer3'];
const tally = {funded: 0, assigned: 0, submitted: 0, reviews: 0, settled: 0, cancelled: 0, transfers: 0, max_active_agent: 0};
let active = 0;
let peakEscrow = 0n;
const batches = await readdir(join(evidence, 'batches'));

const records = async function* (kind) {
    for (const key of batches.filter(x => x.startsWith(kind + '-')).sort()) {
        for (const packet of (await read(join('batches',key))).records) yield packet;
    }
};
const transfer = (from, to, amount) => ({from, to, amount});
function recordedTransfers(packet) {
    return packet.logs.filter(log => log.address.toLowerCase() === opening.token.toLowerCase()).map(log => {
        const parsed = erc20.parseLog(log);
        return parsed && transfer(accountByAddress[parsed.args.from.toLowerCase()],
            accountByAddress[parsed.args.to.toLowerCase()], parsed.args.value);
    }).filter(Boolean);
}
function advance(packet, expected) {
    const observed = recordedTransfers(packet);
    assert.deepEqual(observed, expected, packet.hash);
    for (const move of observed) {
        assert(move.from in ledger && move.to in ledger);
        ledger[move.from] -= move.amount;
        ledger[move.to] += move.amount;
        assert(ledger[move.from] >= 0n);
        tally.transfers++;
    }
    assert.equal(Object.values(partitions).reduce((sum, amount) => sum + amount, 0n), ledger.manager);
}
function compare(snapshot) {
    for (const [role, balance] of Object.entries(ledger)) assert.equal(String(balance), snapshot.balances[role], role);
    for (const [name, amount] of Object.entries(partitions)) assert.equal(String(amount), snapshot.liabilities[name], name);
    assert.equal(String(Object.values(ledger).reduce((sum, amount) => sum + amount, 0n)), snapshot.supply);
}
for await (const packet of records('fund')) {
    const {job: id, method, args, actor} = packet.action;
    assert.equal(method, 'createJob');
    assert.equal(actor, 'employer');
    assert(!jobs.has(id));
    const payout = BigInt(args[1]);
    jobs.set(id, {payout, state: 'funded', reviewIndex: 0});
    partitions.lockedEscrow += payout;
    peakEscrow = partitions.lockedEscrow;
    advance(packet, [transfer('employer','manager',payout)]);
    tally.funded++;
}
compare(checkpoints.funded);
for await (const packet of records('terminal')) {
    const {job: id, method, actor} = packet.action;
    const job = jobs.get(id);
    assert(job);
    const {payout} = job;
    switch (method) {
    case 'cancelJob':
        assert.equal(actor, 'employer');
        assert.equal(job.state, 'funded');
        partitions.lockedEscrow -= payout;
        advance(packet, [transfer('manager','employer',payout)]);
        job.state = 'cancelled';
        tally.cancelled++;
        break;
    case 'applyForJob':
        assert.equal(actor, 'agent');
        assert.equal(job.state, 'funded');
        partitions.lockedAgentBonds += payout;
        advance(packet, [transfer('agent','manager',payout)]);
        job.state = 'assigned';
        assert(++active <= 3);
        tally.max_active_agent = Math.max(active, tally.max_active_agent);
        tally.assigned++;
        break;
    case 'requestJobCompletion':
        assert.equal(actor, 'agent');
        assert.equal(job.state, 'assigned');
        advance(packet, []);
        job.state = 'submitted';
        tally.submitted++;
        break;
    case 'validateJob':
        assert.equal(job.state, 'submitted');
        assert.equal(actor, reviewers[job.reviewIndex++]);
        partitions.lockedValidatorBonds += payout;
        advance(packet, [transfer(actor,'manager',payout)]);
        tally.reviews++;
        break;
    case 'acceptJob': {
        assert.equal(actor, 'employer');
        assert.equal(job.state, 'submitted');
        assert.equal(job.reviewIndex, 3);
        const fee30 = payout * 30n / 100n;
        const fee10 = payout * 10n / 100n;
        const reviewerReward = payout * 8n / 100n / 3n;
        const agentReward = payout - fee30 - fee10 - 3n*reviewerReward;
        const expected = [...reviewers.map(r => transfer('manager', r, payout+reviewerReward)),
            transfer('manager','recipient30',fee30), transfer('manager','recipient10',fee10),
            transfer('manager','agent',agentReward), transfer('manager','agent',payout)];
        partitions.lockedEscrow -= payout;
        partitions.lockedAgentBonds -= payout;
        partitions.lockedValidatorBonds -= 3n*payout;
        advance(packet, expected);
        job.state = 'settled';
        active--;
        tally.settled++;
        break;
    }
    default:
        throw Error('Unexpected enrolled action ' + method);
    }
}
assert.equal(active, 0);
assert.equal(tally.funded, verified.population);
assert.equal(tally.settled + tally.cancelled, tally.funded);
assert.equal(tally.settled, verified.disposition.settled);
assert.equal(tally.cancelled, verified.disposition.cancelled);
for (const item of checkpoints.terminal.jobs) assert.equal(jobs.get(item.id).state, item.state);
compare(checkpoints.terminal);
const extra = executed.recovery_plan_sha256 ? await read('allowance-recovery-receipt.json') : null;
const originalFailures = extra?.failures || [];
for (const evidence of originalFailures) assert.deepEqual(evidence.logs, []);
console.log(JSON.stringify({
    status: 'PASS_EACH_PHASE_ECONOMIC_TRANSFER_AND_BOND',
    plan_sha256: trustedPlan, terminal: trustedTerminal, archive_sha256: trustedArchive,
    applied_actions: verified.funding.receipts + verified.settlement.receipts, failed_actions: originalFailures.length,
    approval_actions: extra ? 1 : 0, counts: tally, peak_escrow: String(peakEscrow),
    terminal_liabilities: checkpoints.terminal.liabilities,
    gas: {fund: verified.funding.gas, settlement: verified.settlement.gas,
        failed: originalFailures.reduce((sum,row) => sum + BigInt(row.gas), 0n).toString(),
        approval: extra?.approval.gas || '0'},
    fee_wei: {fund: verified.funding.fee_wei, settlement: verified.settlement.fee_wei,
        failed: originalFailures.reduce((sum,row) => sum + BigInt(row.fee_wei), 0n).toString(),
        approval: extra?.approval.fee_wei || '0'},
    scope: 'Frozen low-payout same-instance scale fixture, independently checked receipt effects on keyless Geth archive replay.',
}));
