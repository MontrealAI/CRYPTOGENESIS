/** Independently read public receipt facts and economic state after keyless chain import. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join, resolve } from 'node:path';

const [modules, endpoint, application, publicEvidence] = process.argv.slice(2);
const { protocol, hostname } = new URL(endpoint);
assert(protocol === 'http:' && hostname === '127.0.0.1');
const { Contract, JsonRpcProvider } = createRequire(import.meta.url)(resolve(modules));
const receiptBytes = await readFile(join(publicEvidence, 'receipt.json'));
const expected = JSON.parse(receiptBytes);
const { contracts } = JSON.parse(await readFile(application));
const managerABI = contracts['contracts/AGIJobManager.sol'].AGIJobManager.abi;
const tokenABI = contracts['contracts/test/MockERC20.sol'].MockERC20.abi;
const provider = new JsonRpcProvider(endpoint, undefined, { batchMaxCount: 16, cacheTimeout: -1 });
const owner = expected.exercised.recovered_holder;
const liabilities = ['lockedEscrow', 'lockedAgentBonds', 'lockedValidatorBonds', 'lockedDisputeBonds', 'lockedClaims'];

async function fullySettled(manager) {
    const observed = await Promise.all(liabilities.map(field => manager[field]()));
    assert(observed.every(amount => amount === 0n));
}

try {
    assert.deepEqual(await provider.send('eth_accounts', []), []);
    assert.equal(await provider.send('eth_chainId', []), '0x539');
    const rows = [...expected.arms, ...expected.same_instance.cycles.flatMap(cycle => [cycle.direct, cycle.grouped])];
    const measuredReceipts = rows.flatMap(row => [row.helper_deployment, row.approval, ...row.fund, ...row.cancel]).filter(Boolean);
    measuredReceipts.push(...expected.controls, ...expected.exercised.native_bound_observations);
    const records = new Map(measuredReceipts.map(row => [row.hash, row]));
    for (const record of records.values()) {
        const receipt = await provider.send('eth_getTransactionReceipt', [record.hash]);
        assert.equal(receipt.transactionHash, record.hash);
        assert.equal(receipt.blockHash, record.block);
        assert.equal(Number(receipt.status), record.status);
        assert.equal(Number(receipt.gasUsed), record.gas_used);
    }

    const managers = Map.groupBy(rows, row => row.manager);
    for (const variants of managers.values()) {
        const last = variants.at(-1);
        const manager = new Contract(last.manager, managerABI, provider);
        const token = new Contract(last.token, tokenABI, provider);
        await fullySettled(manager);
        for (const id of variants.flatMap(row => row.job_ids)) {
            await assert.rejects(manager.getJobCore(id), error => error.revert?.name === 'JobNotFound');
        }
        assert.equal(await manager.nextJobId(), BigInt(last.job_ids.at(-1)) + 1n);
        assert.equal(await token.balanceOf(owner), BigInt(last.mock_principal));
        assert.equal(await token.totalSupply(), BigInt(last.mock_principal));
        assert.equal(await token.balanceOf(last.manager), 0n);
        assert.equal(await token.allowance(owner, last.wrapper ?? last.manager), 0n);
        if (last.wrapper) {
            assert.equal(await token.balanceOf(last.wrapper), 0n);
            assert.equal(await token.allowance(last.wrapper, last.manager), 0n);
        }
    }
    const rights = expected.exercised;
    const manager = new Contract(rights.manager, managerABI, provider);
    const token = new Contract(await manager.usdcToken(), tokenABI, provider);
    await fullySettled(manager);
    assert.equal(await manager.ownerOf(rights.completion_NFT), owner);
    await assert.rejects(manager.getJobCore(rights.distinct_canceled_Job), error => error.revert?.name === 'JobNotFound');
    assert.equal(await token.totalSupply(), BigInt(rights.final_token_supply));
    assert.equal(await token.balanceOf(owner), 12_000_001n);
    assert.equal(await token.balanceOf(await manager.wallet30()), 3_600_000n);
    assert.equal(await token.balanceOf(await manager.wallet10()), 18_400_000n);
    assert.equal(await token.balanceOf(rights.wrapper), 0n);
    assert.equal(await token.balanceOf(rights.manager), 0n);
    const head = await provider.send('eth_getBlockByNumber', ['latest', false]);
    console.log(JSON.stringify({ chain_id: 1337, account_count: 0, head: { height: Number(head.number),
        block_hash: head.hash, state_root: head.stateRoot }, receipt_count: records.size,
        cancellation_managers: managers.size, completion_manager: rights.manager,
        producer_receipt_sha256: createHash('sha256').update(receiptBytes).digest('hex'), decision: 'PASS' }, null, 2));
} finally {
    provider.destroy();
}
