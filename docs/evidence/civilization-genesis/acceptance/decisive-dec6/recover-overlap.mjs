import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, writeFile} from 'node:fs/promises';
import {createRequire} from 'node:module';

const [, , deps, endpoint, buildFile, results, out] = process.argv;
const {Interface, JsonRpcProvider} = createRequire(import.meta.url)(deps);
const artifact = await readFile(buildFile);
assert.equal(createHash('sha256').update(artifact).digest('hex'), 'f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c');
const build = JSON.parse(artifact);
const managerAbi = new Interface(build.contracts['contracts/AGIJobManager.sol'].AGIJobManager.abi);
const tokenAbi = new Interface(build.contracts['contracts/test/MockERC20.sol'].MockERC20.abi);
const reportBytes = await readFile(results);
const evidence = JSON.parse(reportBytes);
const ethereum = new JsonRpcProvider(endpoint, undefined, {batchMaxCount: 1});
const rpc = (method, args) => ethereum.send(method, args);
assert.equal(new URL(endpoint).hostname, '127.0.0.1');
const address = evidence.original.manager;
const token = evidence.original.token;
const roles = {...evidence.original.roles, manager: address};
const liabilities = ['lockedEscrow','lockedAgentBonds','lockedValidatorBonds','lockedDisputeBonds','lockedClaims'];
const successBytes = await rpc('eth_getBlockByNumber', ['latest', false]);
assert.equal(successBytes.hash, evidence.application_terminal_block.hash);
assert.equal(successBytes.stateRoot, evidence.application_terminal_block.state_root);
assert.equal(BigInt(successBytes.number), 70n);
assert.equal(await rpc('eth_chainId', []), '0x539');
const verifyReceipt = async row => {
    const verify = await rpc('eth_getTransactionReceipt', [row.hash]);
    assert.equal(row.block, verify.blockHash);
    assert.equal(BigInt(row.status), BigInt(verify.status));
    assert.equal(BigInt(row.gasUsed), BigInt(verify.gasUsed));
    assert.equal(BigInt(row.feeWei), BigInt(verify.gasUsed) * BigInt(verify.effectiveGasPrice));
    if (row.logs) assert.deepEqual(row.logs, verify.logs);
};
const at = async (abi, target, block, name, args = []) => {
    const data = abi.encodeFunctionData(name, args);
    const value = await rpc('eth_call', [{to: target, data}, {blockHash:block, requireCanonical:true}]);
    return abi.decodeFunctionResult(name, value)[0];
};
try {
    for (const record of evidence.original.transactions) await verifyReceipt(record);
    for (const row of evidence.continuation.rows) {
        await verifyReceipt(row.signed);
        const hash = row.signed.block;
        for (const [role, actor] of Object.entries(roles)) {
            const val = await at(tokenAbi, token, hash, 'balanceOf', [actor]);
            assert.equal(val.toString(), row.state.balances[role]);
        }
        for (const name of liabilities) {
            const val = await at(managerAbi, address, hash, name);
            assert.equal(val.toString(), row.state.liabilities[name]);
        }
        const supply = await at(tokenAbi, token, hash, 'totalSupply');
        assert.equal(supply.toString(), row.state.supply);
    }
    assert.equal(await at(managerAbi, address, evidence.application_terminal_block.hash, 'nextTokenId'), 4n);
    const checked = {
        status: 'PASS_FRESH_KEYLESS_GETH_OSAKA_OVERLAP_READBACK',
        terminal: evidence.application_terminal_block, receipts: evidence.original.transactions.length + evidence.continuation.rows.length,
        application_state_checkpoints: evidence.continuation.rows.length, state_values_per_checkpoint: 15,
        manifest_sha256: createHash('sha256').update(reportBytes).digest('hex'),
        scope: 'Fresh loopback-only archive import, no local signer files and no consensus-layer finality claim.',
    };
    await writeFile(out, JSON.stringify(checked, null, 2) + '\n', {flag:'wx'});
    console.log(JSON.stringify(checked));
} finally {
    ethereum.destroy();
}
