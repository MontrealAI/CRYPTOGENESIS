import assert from 'node:assert/strict';
import { mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { setupGuard } from './geth-resources.mjs';
import { streamJobRows } from './geth-stream.mjs';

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
