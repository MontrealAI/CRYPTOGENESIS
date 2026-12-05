import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { createReadStream, createWriteStream } from 'node:fs';
import { access, open, rename } from 'node:fs/promises';
import { basename, dirname } from 'node:path';
import { createInterface } from 'node:readline';
import { pipeline } from 'node:stream/promises';

async function exists(path) {
    try { await access(path); return true; } catch (error) {
        if (error.code !== 'ENOENT') throw error;
        return false;
    }
}

async function checkAgainstRetained(path, observed) {
    const digest = createHash('sha256');
    const input = createReadStream(path);
    let bytes = 0;
    input.on('data', chunk => { bytes += chunk.length; digest.update(chunk); });
    const reader = createInterface({input, crlfDelay: Infinity});
    const iterator = reader[Symbol.asyncIterator]();
    let entries = 0;
    try {
        for await (const row of observed) {
            const live = await iterator.next();
            assert.equal(live.done, false, 'Retained checkpoint has missing rows');
            assert.equal(live.value, JSON.stringify(row), 'Changed retained Job row ' + row.id);
            entries++;
        }
        assert.equal((await iterator.next()).done, true, 'Unexpected extra rows in retained Job checkpoint');
    } finally {
        reader.close();
        input.destroy();
    }
    return {entries, bytes, sha256: digest.digest('hex')};
}

/** Stream a same-block checkpoint, or compare every live row against its existing frozen copy. */
export async function streamJobRows(path, observed, phase, expectedCount) {
    let counters;
    if (await exists(path)) {
        counters = await checkAgainstRetained(path, observed);
    } else {
        assert.equal(phase, 'apply', 'Fresh reader needs a retained streamed checkpoint');
        const partial = path + '.partial';
        const digest = createHash('sha256');
        let bytes = 0;
        let entries = 0;
        const append = async function* () {
            for await (const row of observed) {
                const encoded = Buffer.from(JSON.stringify(row) + '\n');
                bytes += encoded.length;
                digest.update(encoded);
                entries++;
                yield encoded;
            }
        };
        await pipeline(append(), createWriteStream(partial, {mode: 0o600}));
        assert.equal(entries, expectedCount);
        const file = await open(partial, 'r');
        try { await file.sync(); } finally { await file.close(); }
        await rename(partial, path);
        const directory = await open(dirname(path), 'r');
        try { await directory.sync(); } finally { await directory.close(); }
        counters = {entries, bytes, sha256: digest.digest('hex')};
    }
    assert.equal(counters.entries, expectedCount);
    return {encoding: 'NDJSON_UTF8', file: basename(path), ...counters};
}
