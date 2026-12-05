import { createHash } from 'node:crypto';
import { open, readFile, statfs } from 'node:fs/promises';
import { join } from 'node:path';
import assert from 'node:assert/strict';

async function hostState(work) {
    const [fs, meminfo] = await Promise.all([statfs(work), readFile('/proc/meminfo', 'utf8')]);
    const available = meminfo.match(/^MemAvailable:\s+(\d+) kB$/m);
    assert(available && fs.bsize > 0 && fs.files > 0, 'Unable to measure campaign disk, inode, or memory headroom');
    return {
        free_bytes: fs.bavail * fs.bsize,
        free_inodes: fs.ffree,
        available_memory_bytes: Number(available[1]) * 1024,
        driver_rss_bytes: process.memoryUsage.rss(),
    };
}

async function readAnchor(path, proposed, phase) {
    if (phase === 'verify') return JSON.parse(await readFile(path, 'utf8'));
    try {
        const file = await open(path, 'wx', 0o600);
        try {
            await file.writeFile(JSON.stringify(proposed) + '\n');
            await file.sync();
            return proposed;
        } finally {
            await file.close();
        }
    } catch (error) {
        if (error.code !== 'EEXIST') throw error;
        return JSON.parse(await readFile(path, 'utf8'));
    }
}

export async function setupGuard(work, planSha, phase, envelope) {
    if (!envelope) return null;
    const proposed = ['minimum_free_bytes', 'window_reserved_bytes', 'minimum_free_inodes',
        'window_reserved_inodes', 'minimum_available_memory_bytes', 'maximum_driver_rss_bytes',
        'wall_budget_seconds', 'window_reserved_seconds'];
    for (const key of proposed) assert(Number.isSafeInteger(envelope[key]) && envelope[key] > 0, key);
    assert(envelope.minimum_free_bytes >= 3 * 1024 ** 3);
    assert(envelope.window_reserved_seconds < envelope.wall_budget_seconds);
    const boot = createHash('sha256').update(await readFile('/proc/sys/kernel/random/boot_id')).digest('hex');
    const start = process.hrtime.bigint();
    const anchor = await readAnchor(join(work, 'resource-anchor.json'), {
        plan_sha256: planSha, boot_id_sha256: boot, started_ns: String(start),
        deadline_ns: String(start + BigInt(envelope.wall_budget_seconds) * 1_000_000_000n),
    }, phase);
    assert.equal(anchor.plan_sha256, planSha);
    assert.equal(anchor.boot_id_sha256, boot);
    assert.equal(BigInt(anchor.deadline_ns) - BigInt(anchor.started_ns),
        BigInt(envelope.wall_budget_seconds) * 1_000_000_000n);
    return async (stage, lastVerifiedHeight) => {
        const state = await hostState(work);
        const remaining = BigInt(anchor.deadline_ns) - process.hrtime.bigint();
        const reasons = [];
        if (state.free_bytes < envelope.minimum_free_bytes + envelope.window_reserved_bytes) reasons.push('disk');
        if (state.free_inodes < envelope.minimum_free_inodes + envelope.window_reserved_inodes) reasons.push('inodes');
        if (state.available_memory_bytes < envelope.minimum_available_memory_bytes) reasons.push('memory');
        if (state.driver_rss_bytes > envelope.maximum_driver_rss_bytes) reasons.push('driver_rss');
        if (remaining < BigInt(envelope.window_reserved_seconds) * 1_000_000_000n) reasons.push('time');
        const decision = {
            schema: 'sovereign.agijobmanager-geth-resource-window.v1', phase,
            plan_sha256: planSha, stage, last_verified_height: lastVerifiedHeight,
            ...state, remaining_nanoseconds: String(remaining), reasons,
            status: reasons.length ? 'REFUSE_WINDOW_KEEP_VERIFIED_CHECKPOINT' : 'PASS_WINDOW_HEADROOM',
        };
        const receipt = await open(join(work, 'evidence', 'resource-windows.ndjson'), 'a', 0o600);
        try {
            await receipt.writeFile(JSON.stringify(decision) + '\n');
            await receipt.sync();
        } finally {
            await receipt.close();
        }
        if (reasons.length) throw new Error('Local resource guard refused next window: ' + reasons.join(', '));
        return decision;
    };
}
