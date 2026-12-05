import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { setupGuard } from './geth-resources.mjs';
import { streamJobRows } from './geth-stream.mjs';
import { planCapitalization, verifyRetainedWindow } from './geth-workload.mjs';

const rows = [{id: 2, state: 'funded'}, {id: 3, state: 'funded'}];
async function* observed(source = rows) { yield* source; }

test('streamed checkpoint replays exact rows and refuses changes, omissions and additions', async () => {
    const work = await mkdtemp(join(tmpdir(), 'geth-checkpoint-'));
    const path = join(work, 'funded.ndjson');
    const source = await streamJobRows(path, observed(), 'apply', 2);
    assert.equal(source.entries, 2);
    assert.deepEqual(await streamJobRows(path, observed(), 'verify', 2), source);
    await assert.rejects(streamJobRows(path, observed([{id: 4}, rows[1]]), 'verify', 2), /Changed retained Job row/);
    await assert.rejects(streamJobRows(path, observed(rows.slice(0, 1)), 'verify', 2), /Unexpected extra rows/);
    await assert.rejects(streamJobRows(path, observed([...rows, {id: 4}]), 'verify', 3), /missing rows/);
    assert.equal((await readFile(path, 'utf8')).split('\n').length, 3);
});

test('interrupted capture cannot appear as a completed checkpoint', async () => {
    const work = await mkdtemp(join(tmpdir(), 'geth-checkpoint-interrupt-'));
    const path = join(work, 'funded.ndjson');
    async function* interrupted() { yield rows[0]; throw new Error('test checkpoint interrupted'); }
    await assert.rejects(streamJobRows(path, interrupted(), 'apply', 2), /interrupted/);
    await assert.rejects(readFile(path), {code: 'ENOENT'});
    const replayable = await streamJobRows(path, observed(), 'apply', 2);
    assert.deepEqual(await streamJobRows(path, observed(), 'verify', 2), replayable);
});

test('resource refusal retains the last verified height and keeps the original deadline across restart', async () => {
    const work = await mkdtemp(join(tmpdir(), 'geth-resource-'));
    await mkdir(join(work, 'evidence'));
    const envelope = {
        minimum_free_bytes: 10_000_000_000_000, window_reserved_bytes: 1, minimum_free_inodes: 1,
        window_reserved_inodes: 1, minimum_available_memory_bytes: 1, maximum_driver_rss_bytes: 1,
        wall_budget_seconds: 600, window_reserved_seconds: 1,
    };
    const plan = 'b'.repeat(64);
    const apply = await setupGuard(work, plan, 'apply', envelope);
    await assert.rejects(apply('fund-receipt-window', 161), /disk, driver_rss/);
    const restart = await setupGuard(work, plan, 'verify', envelope);
    await assert.rejects(restart('fund-receipt-window', 161), /disk, driver_rss/);
    const receipts = (await readFile(join(work, 'evidence', 'resource-windows.ndjson'), 'utf8')).trim().split('\n').map(JSON.parse);
    assert.equal(receipts.length, 2);
    assert(receipts.every(row => row.last_verified_height === 161));
    assert(receipts.every(row => row.status === 'REFUSE_WINDOW_KEEP_VERIFIED_CHECKPOINT'));
    assert(BigInt(receipts[1].remaining_nanoseconds) <= BigInt(receipts[0].remaining_nanoseconds));
    const path = join(work, 'resource-anchor.json');
    const anchor = JSON.parse(await readFile(path, 'utf8'));
    await writeFile(path, JSON.stringify({...anchor, boot_id_sha256: 'f'.repeat(64)}));
    await assert.rejects(setupGuard(work, plan, 'verify', envelope), /strictly equal/);
});

test('funded-only capitalization authorizes only nonzero deficits and preserves excess capacity', () => {
    for (const fixture of [
        {balance: 150n, allowance: 140n, mint: 0n, increase: 0n, operations: []},
        {balance: 90n, allowance: 140n, mint: 10n, increase: 0n, operations: ['mint']},
        {balance: 150n, allowance: 99n, mint: 0n, increase: 1n, operations: ['increaseAllowance']},
        {balance: 90n, allowance: 99n, mint: 10n, increase: 1n, operations: ['mint', 'increaseAllowance']},
    ]) {
        const opening = {balances: {employer: String(fixture.balance)}, supply: '200'};
        const actual = planCapitalization(100n, opening, String(fixture.allowance));
        assert.deepEqual(actual.operations.map(({method}) => method), fixture.operations);
        assert.equal(actual.descriptor.maximum_new_authorization_transactions, fixture.operations.length);
        assert.equal(actual.descriptor.governor_mint_to_employer_micro_units, Number(fixture.mint));
        assert.equal(actual.descriptor.employer_increase_manager_allowance_micro_units, Number(fixture.increase));
        assert.equal(actual.employerBalance, String(fixture.balance + fixture.mint));
        assert.equal(actual.employerAllowance, String(fixture.allowance + fixture.increase));
        assert.equal(actual.descriptor.expected_supply_micro_units, Number(200n + fixture.mint));
    }
});

test('capitalization fields stay compatible with the original 10K and 100K two-authorization plans', () => {
    const opening = {balances: {employer: '399999999'}, supply: '840000000'};
    for (const [escrow, topup, increase, supply] of [
        [1000039994n, 600039995, 600039996, 1440039995],
        [10000399995n, 9600399996, 9600399997, 10440399996],
    ]) {
        const actual = planCapitalization(escrow, opening, '399999998');
        assert.equal(actual.employerBalance, String(escrow));
        assert.equal(actual.employerAllowance, String(escrow));
        assert.deepEqual(actual.descriptor, {
            opening_employer_balance_micro_units: 399999999,
            opening_employer_allowance_micro_units: 399999998,
            opening_supply_micro_units: 840000000,
            required_escrow_micro_units: Number(escrow),
            governor_mint_to_employer_micro_units: topup,
            employer_increase_manager_allowance_micro_units: increase,
            expected_supply_micro_units: supply,
            additional_roles: [],
            maximum_new_authorization_transactions: 2,
        });
    }
});

test('interrupted recovery reconciles the signed original window against verified replacements', async () => {
    const actions = [{method: 'applyForJob', job: 466}, {method: 'applyForJob', job: 467}];
    const planSha = 'a'.repeat(64);
    const genesisSha = 'b'.repeat(64);
    const pending = {plan_sha256: planSha, config_genesis_sha256: genesisSha, phase: 'terminal', index: 588,
        actions, raw: ['original-success', 'original-revert']};
    const records = [{action: actions[0], hash: 'original-success'}, {action: actions[1], hash: 'replacement-success'}];
    let reads = 0;
    const identity = {planSha, genesisSha, actions, hashRaw: value => value};
    const recovery = {originalHashes: ['original-success', 'original-revert'], read: async () => {
        reads++;
        return records;
    }};
    await verifyRetainedWindow(pending, records, {...identity, recovery});
    assert.equal(reads, 1);
    await assert.rejects(verifyRetainedWindow({...pending, raw: ['original-success', 'other-intent']},
        records, {...identity, recovery}));
    await assert.rejects(verifyRetainedWindow({...pending, config_genesis_sha256: 'other-genesis'},
        records, {...identity, recovery}));
    assert.equal(reads, 1);
    await assert.rejects(verifyRetainedWindow(pending, records, {...identity, recovery: {
        ...recovery, read: async () => { throw new Error('recovery receipt missing'); },
    }}), /recovery receipt missing/);
    await assert.rejects(verifyRetainedWindow(pending, records, {...identity, recovery: {
        ...recovery, read: async () => [records[0], {...records[1], hash: 'unrelated-success'}],
    }}));
    await assert.rejects(verifyRetainedWindow(pending, records, identity));
    await verifyRetainedWindow({...pending, raw: ['original-success', 'replacement-success']}, records, identity);
});
