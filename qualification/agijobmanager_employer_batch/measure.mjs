/** Measure an isolated v1.20.2 employer architecture against matching Geth controls. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';

const [root, endpoint, application, helperFile, output] = process.argv.slice(2);
const url = new URL(endpoint);
assert.equal(url.protocol, 'http:');
assert.equal(url.hostname, '127.0.0.1');
const { Contract, Interface, JsonRpcProvider, MaxUint256, Wallet, ZeroAddress, ZeroHash, keccak256, toQuantity } =
    createRequire(import.meta.url)(resolve(root));
const provider = new JsonRpcProvider(endpoint, undefined, { batchMaxCount: 1, cacheTimeout: -1 });
const rpc = (method, params = []) => provider.send(method, params);
const raw = await readFile(application);
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const approvedBuild = 'f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c';
assert.equal(sha256(raw), approvedBuild);
assert.equal(await rpc('eth_chainId'), '0x539');
assert.match(await rpc('web3_clientVersion'), /^Geth\/v1\.17\.11-stable-8f1cb155/);
const app = JSON.parse(raw).contracts;
const batch = JSON.parse(await readFile(helperFile));
assert(!batch.errors?.some(issue => issue.severity === 'error'), JSON.stringify(batch.errors));
const helper = batch.contracts['ValuelessEmployerBatch.sol'].ValuelessEmployerBatch;
const managerFile = 'contracts/AGIJobManager.sol';
const tokenFile = 'contracts/test/MockERC20.sol';
const managerArt = app[managerFile].AGIJobManager;
const tokenArt = app[tokenFile].MockERC20;
const managerABI = new Interface(managerArt.abi);
const tokenABI = new Interface(tokenArt.abi);
const helperABI = new Interface(helper.abi);
const actors = Object.fromEntries(['governance', 'owner', 'agent'].map(role => [role, Wallet.createRandom()]));
const accounts = await rpc('eth_accounts');
assert.equal(accounts.length, 1);
const costs = [];

async function confirmed(hash) {
    for (let index = 0; index < 200; index++) {
        try {
            const receipt = await rpc('eth_getTransactionReceipt', [hash]);
            if (receipt) return receipt;
        } catch (error) {
            if (!JSON.stringify(error).includes('transaction indexing is in progress')) throw error;
        }
        await new Promise(done => setTimeout(done, 40));
    }
    throw new Error('local receipt deadline exceeded');
}

async function send(label, actor, to, data, { gas = 2_000_000n, ok = true, trace = false } = {}) {
    const signer = actors[actor];
    const tx = await signer.signTransaction({ chainId: 1337, type: 0, to, data, gasLimit: gas,
        nonce: Number(BigInt(await rpc('eth_getTransactionCount', [signer.address, 'pending']))),
        gasPrice: BigInt(await rpc('eth_gasPrice')) });
    const receipt = await confirmed(await rpc('eth_sendRawTransaction', [tx]));
    assert.equal(BigInt(receipt.status), ok ? 1n : 0n, label);
    const cost = { label, hash: receipt.transactionHash, block: receipt.blockHash, status: Number(receipt.status),
        gas_limit: Number(gas), gas_used: Number(BigInt(receipt.gasUsed)), calldata_bytes: (data.length - 2) / 2,
        envelope_bytes: (tx.length - 2) / 2, ...(trace ? await storage(receipt.transactionHash) : {}) };
    costs.push(cost);
    return { receipt, cost };
}

async function storage(hash) {
    const seen = await rpc('debug_traceTransaction', [hash, { tracer: 'prestateTracer' }]);
    const { pre, post } = await rpc('debug_traceTransaction', [hash,
        { tracer: 'prestateTracer', tracerConfig: { diffMode: true } }]);
    const addresses = new Set([...Object.keys(pre), ...Object.keys(post)]);
    let writes = 0;
    for (const address of addresses) {
        const before = pre[address]?.storage ?? {};
        const after = post[address]?.storage ?? {};
        for (const key of new Set([...Object.keys(before), ...Object.keys(after)])) {
            if (before[key] !== after[key]) writes++;
        }
    }
    return { traced_accounts: Object.keys(seen).length, traced_slots: Object.values(seen).reduce(
        (sum, entry) => sum + Object.keys(entry.storage ?? {}).length, 0), net_storage_slot_writes: writes };
}

function relocate(template, refs, addresses, fixed) {
    const code = Array.from(template);
    for (const [file, libs] of Object.entries(refs)) {
        for (const [name, sites] of Object.entries(libs)) {
            for (const { start, length } of sites) {
                assert.equal(length, 20);
                code.splice(start * 2, length * 2, ...addresses[`${file}:${name}`].slice(2).toLowerCase());
            }
        }
    }
    for (const sites of Object.values(fixed?.refs ?? {})) {
        for (const { start, length } of sites) {
            assert.equal(length, 32);
            code.splice(start * 2, length * 2, ...fixed.address.slice(2).toLowerCase().padStart(64, '0'));
        }
    }
    return code.join('');
}

const libraries = {};
async function deploy(art, label, args, actor = 'governance', trace = false) {
    const init = art.evm.bytecode;
    for (const [file, names] of Object.entries(init.linkReferences)) {
        for (const name of Object.keys(names)) {
            const key = `${file}:${name}`;
            if (!libraries[key]) libraries[key] = (await deploy(app[file][name], name, [])).address;
        }
    }
    const data = '0x' + relocate(init.object, init.linkReferences, libraries) + new Interface(art.abi).encodeDeploy(args).slice(2);
    const call = await send('deploy ' + label, actor, null, data, { gas: 8_000_000n, trace });
    assert(call.receipt.contractAddress, label);
    return { address: call.receipt.contractAddress, cost: call.cost };
}

const owner = actors.owner.address;
const agent = actors.agent.address;
const transact = (kind, actor, address, abi, method, args, options) =>
    send(`${kind}: ${method}`, actor, address, abi.encodeFunctionData(method, args), options);
const liabilities = ['lockedEscrow', 'lockedAgentBonds', 'lockedValidatorBonds', 'lockedDisputeBonds', 'lockedClaims'];

async function open(wrapped) {
    const { address: token } = await deploy(tokenArt, 'unchanged MockERC20', []);
    const { address: manager } = await deploy(managerArt, 'unchanged AGIJobManager', [token, 'ipfs://',
        [ZeroAddress, ZeroAddress], Array(4).fill(ZeroHash), [ZeroHash, ZeroHash],
        [actors.governance.address, agent], actors.governance.address]);
    const runtime = managerArt.evm.deployedBytecode;
    const exact = '0x' + relocate(runtime.object, runtime.linkReferences, libraries,
        { refs: runtime.immutableReferences, address: token });
    assert.equal(await provider.getCode(manager), exact);
    assert.equal(await provider.getCode(token), '0x' + tokenArt.evm.deployedBytecode.object);
    const deployed = wrapped ? await deploy(helper, 'fixed employer helper', [manager, token, keccak256(exact)], 'owner', true) : null;
    await transact('opening', 'governance', manager, managerABI, 'unpauseIntake', []);
    return { token, manager, helper: deployed?.address, helper_deployment: deployed?.cost,
        tokenView: new Contract(token, tokenArt.abi, provider), managerView: new Contract(manager, managerArt.abi, provider) };
}

async function checkTerminal(fixture, ids, expected, expectedSupply) {
    const { tokenView: token, managerView: manager } = fixture;
    for (const id of ids) await assert.rejects(manager.getJobCore(id), error => error.revert?.name === 'JobNotFound');
    for (const field of liabilities) assert.equal(await manager[field](), 0n, field);
    assert.equal(await token.balanceOf(owner), expected);
    assert.equal(await token.balanceOf(fixture.manager), 0n);
    assert.equal(await token.totalSupply(), expectedSupply);
    if (fixture.helper) {
        assert.equal(await token.balanceOf(fixture.helper), 0n);
        assert.equal(await token.allowance(fixture.helper, fixture.manager), 0n);
    }
    assert.equal(await token.allowance(owner, fixture.helper ?? fixture.manager), 0n);
}

function requests(count) {
    return Array.from({ length: count }, (_, i) => {
        const prefix = `ipfs://matched-employer-batch-${i}-`;
        return [prefix.padEnd(96, 'x'), 12_000_000n + BigInt(i), 3600n + BigInt(i), 't'.repeat(128)];
    });
}

async function run(mode, count, fixture, exerciseControls = false) {
    const { token, manager, helper: wrapper, managerView } = fixture;
    const jobs = requests(count);
    const total = jobs.reduce((sum, row) => sum + row[1], 0n);
    const first = await managerView.nextJobId();
    if (first === 0n) await transact('opening', 'governance', token, tokenABI, 'mint', [owner, total]);
    if (exerciseControls && mode === 'batch' && count === 6) {
        const unsigned = new Contract(wrapper, helper.abi, provider);
        await transact('owner approval control', 'owner', token, tokenABI, 'approve', [wrapper, MaxUint256]);
        await assert.rejects(unsigned.createJobs.staticCall(jobs, { from: owner }), error => error.revert?.name === 'InvalidBatch');
        await transact('unbounded allowance refusal', 'owner', wrapper, helperABI, 'createJobs', [jobs], { ok: false });
        assert.equal(await managerView.nextJobId(), first);
        assert.equal(await fixture.tokenView.balanceOf(owner), total);
        await transact('owner approval control', 'owner', token, tokenABI, 'approve', [wrapper, 0]);
        await assert.rejects(unsigned.createJobs.staticCall(requests(7), { from: owner }), error => error.revert?.name === 'InvalidBatch');
        await transact('batch cap', 'owner', wrapper, helperABI, 'createJobs', [requests(7)], { ok: false });
        assert.equal(await managerView.nextJobId(), first);
    }
    const approval = await transact('opening', 'owner', token, tokenABI, 'approve', [wrapper ?? manager, total]);
    const measured = {fund: [], cancel: []};
    const receipts = [];
    if (mode === 'batch') {
        receipts.push(await transact(mode, 'owner', wrapper, helperABI, 'createJobs', [jobs], { trace: true }));
    } else {
        for (const job of jobs) receipts.push(await transact(mode, 'owner', wrapper ?? manager, wrapper ? helperABI : managerABI,
            wrapper ? 'createJobs' : 'createJob', wrapper ? [[job]] : job, { trace: true }));
    }
    const created = receipts.flatMap(call => call.receipt.logs.filter(log => log.address.toLowerCase() === manager.toLowerCase())
        .map(log => managerABI.parseLog(log)).filter(decoded => decoded?.name === 'JobCreated').map(decoded => decoded.args));
    const ids = created.map(event => event.jobId);
    assert.deepEqual(ids, jobs.map((_, i) => first + BigInt(i)));
    measured.fund = receipts.map(call => call.cost);
    assert.equal(await managerView.lockedEscrow(), total);
    for (const [index, id] of ids.entries()) {
        const row = await managerView.getJobCore(id);
        const [spec, payout, duration, details] = jobs[index];
        assert.deepEqual(Array.from(created[index]), [id, spec, payout, duration, details]);
        assert.equal(row.employer.toLowerCase(), (wrapper ?? owner).toLowerCase());
        assert.equal(row.payout, payout);
        assert.equal(row.duration, duration);
        assert.equal(await managerView.getJobSpecURI(id), spec);
    }
    if (exerciseControls && mode === 'batch' && count === 6) {
        await transact('owner boundary', 'agent', wrapper, helperABI, 'cancelJobs', [[first]], { ok: false });
        await transact('escrow atomicity', 'owner', wrapper, helperABI, 'cancelJobs', [[first, first]], { ok: false });
        assert.equal(await managerView.lockedEscrow(), total);
        assert.equal((await managerView.getJobCore(first)).payout, jobs[0][1]);
    }
    const groups = mode === 'batch' ? [ids] : ids.map(id => [id]);
    for (const group of groups) measured.cancel.push((await transact(mode, 'owner', wrapper ?? manager,
        wrapper ? helperABI : managerABI, wrapper ? 'cancelJobs' : 'cancelJob', [wrapper ? group : group[0]], { trace: true })).cost);
    await checkTerminal(fixture, ids, total, total);
    return { mode, count, job_ids: ids.map(String), mock_principal: total.toString(), manager, token, wrapper,
        approval: approval.cost, helper_deployment: fixture.helper_deployment, ...measured,
        terminal: { paid_back_to_owner: total.toString(), escrow: '0', remaining_allowances: '0', supply: total.toString() } };
}

function operatingGas(row) {
    return [row.approval, ...row.fund, ...row.cancel].reduce((sum, record) => sum + record.gas_used, 0);
}

async function repeated() {
    const directFixture = await open(false);
    const groupedFixture = await open(true);
    let cumulativeDirect = 0;
    let cumulativeGrouped = groupedFixture.helper_deployment.gas_used;
    const cycles = [];
    for (let cycle = 1; cycle <= 5; cycle++) {
        const direct = await run('direct', 6, directFixture);
        const grouped = await run('batch', 6, groupedFixture);
        cumulativeDirect += operatingGas(direct);
        cumulativeGrouped += operatingGas(grouped);
        cycles.push({cycle, direct, grouped, cumulative_direct_gas: cumulativeDirect, cumulative_grouped_gas: cumulativeGrouped});
    }
    return { cycles, first_grouped_win_including_deployment: cycles.find(cycle =>
        cycle.cumulative_grouped_gas < cycle.cumulative_direct_gas)?.cycle ?? null };
}

async function rights() {
    const fixture = await open(true);
    const { token, manager, helper: wrapper, tokenView, managerView } = fixture;
    const jobs = requests(2);
    const total = jobs.reduce((sum, row) => sum + row[1], 0n);
    const seed = 10_000_000n;
    await transact('rights', 'governance', token, tokenABI, 'mint', [owner, total]);
    await transact('rights', 'governance', token, tokenABI, 'mint', [agent, seed]);
    await transact('rights', 'governance', manager, managerABI, 'addAdditionalAgent', [agent]);
    await transact('rights', 'owner', token, tokenABI, 'approve', [wrapper, total]);
    await transact('rights', 'agent', token, tokenABI, 'approve', [manager, seed]);
    await transact('rights', 'owner', wrapper, helperABI, 'createJobs', [jobs]);
    await transact('rights', 'agent', manager, managerABI, 'applyForJob', [0, '', []]);
    const bond = 1_000_000n + 1_000_000n * jobs[0][2] / 10_000_000n;
    assert.equal(await managerView.lockedAgentBonds(), bond);
    assert.equal(await tokenView.balanceOf(agent), seed - bond);
    await transact('rights', 'agent', manager, managerABI, 'requestJobCompletion', [0, 'ipfs://wrapper-observed-result']);
    await transact('rights', 'owner', manager, managerABI, 'acceptJob', [0], { ok: false });
    const accepted = await transact('rights', 'owner', wrapper, helperABI, 'acceptJob', [0], { trace: true });
    assert.equal((await managerView.ownerOf(0)).toLowerCase(), wrapper.toLowerCase());
    const distribution = accepted.receipt.logs.filter(log => log.address.toLowerCase() === manager.toLowerCase())
        .map(log => managerABI.parseLog(log)).find(event => event?.name === 'JobPayoutDistributed');
    assert.deepEqual(Array.from(distribution.args), [0n, 0n, 3_600_000n, 1_200_000n, 7_200_000n]);
    assert.equal(await tokenView.balanceOf(agent), seed + 8_400_000n);
    assert.equal(await tokenView.balanceOf(actors.governance.address), 3_600_000n);
    await transact('rights', 'agent', wrapper, helperABI, 'collectCompletionNFT', [0], { ok: false });
    const collected = await transact('rights', 'owner', wrapper, helperABI, 'collectCompletionNFT', [0], { trace: true });
    assert.equal((await managerView.ownerOf(0)).toLowerCase(), owner.toLowerCase());
    assert.equal((await managerView.getJobCore(1)).payout, jobs[1][1]);
    await transact('rights', 'owner', wrapper, helperABI, 'cancelJobs', [[1]]);
    for (const field of liabilities) assert.equal(await managerView[field](), 0n, field);
    assert.equal(await tokenView.balanceOf(owner), jobs[1][1]);
    assert.equal(await tokenView.balanceOf(wrapper), 0n);
    const distinctHolders = [owner, agent, wrapper, manager, actors.governance.address];
    const accounted = (await Promise.all(distinctHolders.map(address => tokenView.balanceOf(address))))
        .reduce((sum, value) => sum + value, 0n);
    assert.equal(await tokenView.totalSupply(), accounted);
    assert.equal(accounted, seed + total);
    return { manager, wrapper, completion_NFT: '0', initial_holder: wrapper, recovered_holder: owner,
        distinct_canceled_Job: '1', final_token_supply: accounted.toString(), final_escrow: '0',
        payout: { agent: '7200000', wallet30: '3600000', wallet10: '1200000', validators: '0', agent_bond_returned: bond.toString() },
        native_bound_observations: [accepted.cost, collected.cost] };
}

try {
    for (const actor of Object.values(actors)) {
        const funded = await rpc('eth_sendTransaction', [{ from: accounts[0], to: actor.address, value: toQuantity(10n ** 18n) }]);
        assert.equal((await confirmed(funded)).status, '0x1');
    }
    const arms = [];
    for (const count of [1, 3, 6]) {
        for (const mode of ['direct', 'wrapper-single', 'batch']) {
            arms.push(await run(mode, count, await open(mode !== 'direct'), true));
        }
    }
    const sameInstance = await repeated();
    const exercised = await rights();
    await writeFile(output, JSON.stringify({ schema: 'sov.agijobmanager-employer-batch-local/v1',
        source: '5d5670df9dbbc79da115e0a44b71989f34df58c1', application_build_sha256: approvedBuild,
        scope: 'Fresh Geth Prague development chain ID 1337. Wrapper owns distinct Jobs and relays one authenticated employer.',
        arms, same_instance: sameInstance, exercised, controls: costs.filter(record => !record.status),
        financial_authority: false }, null, 2) + '\n', { flag: 'wx' });
} finally {
    provider.destroy();
}
