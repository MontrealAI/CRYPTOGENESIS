/** Bounded stages for the frozen issue #72 application workload on disposable local Geth. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, open, readFile, rename } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join, resolve } from 'node:path';
import { setTimeout } from 'node:timers/promises';
import { setupGuard } from './geth-resources.mjs';
import { streamJobRows } from './geth-stream.mjs';
import { planCapitalization, verifyRetainedWindow } from './geth-workload.mjs';

const [mode, ethersRoot, endpoint, buildPath, planPath, work, count] = process.argv.slice(2);
assert(['apply', 'verify'].includes(mode));
const uri = new URL(endpoint);
assert.equal(uri.protocol, 'http:');
assert.equal(uri.hostname, '127.0.0.1');
const ethers = createRequire(import.meta.url)(resolve(ethersRoot));
const { Interface, JsonRpcProvider, Wallet, ZeroAddress, keccak256 } = ethers;
const out = join(work, 'evidence');
const fromFile = async path => JSON.parse(await readFile(path));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const put = async (path, value) => {
    const file = await open(path + '.partial', 'w', 0o600);
    try {
        await file.writeFile(JSON.stringify(value) + '\n');
        await file.sync();
    } finally {
        await file.close();
    }
    await rename(path + '.partial', path);
    const directory = await open(resolve(path, '..'), 'r');
    try { await directory.sync(); } finally { await directory.close(); }
};
const getOptional = async path => {
    try { return await fromFile(path); } catch (error) {
        if (error.code !== 'ENOENT') throw error;
        return null;
    }
};
const planBytes = await readFile(planPath);
const plan = JSON.parse(planBytes);
const planSha = sha(planBytes);
const fundedOnly = plan.qualification_scope === 'FUND_ONLY';
assert.equal(fundedOnly, Boolean(plan.capitalization));
const capitalization = plan.capitalization;
const streamlined = plan.checkpoint_layout === 'FUNDED_NDJSON_V1';
if (streamlined) assert(fundedOnly);
if (plan.checkpoint_layout) assert(streamlined, 'unsupported checkpoint layout');
assert.equal(plan.schema, 'sovereign.agijobmanager-transcendence-plan.v1');
assert.equal(plan.application_commit, '5d5670df9dbbc79da115e0a44b71989f34df58c1');
assert.equal(plan.application_release, 'v1.20.2');
assert.equal(plan.population, Number(count));
assert(Number.isSafeInteger(plan.population) && plan.population > 0);
assert.equal(plan.starting_next_job_id, 2);
assert.equal(plan.starting_next_token_id, 1);
assert.equal(plan.assignment_timeout_seconds, 3600);
assert.equal(plan.max_assigned_per_wave, 3);
assert.equal(plan.validation_reward_percent, 8);
assert.equal(plan.details, 'Valueless matched workload');
assert.deepEqual(plan.reviewers, ['reviewer1', 'reviewer2', 'reviewer3']);
assert.deepEqual(plan.funding, {
    payout_origin_micro_units: 100001, payout_cycle: 7, cancel_cycle: 4, zero_based_cancel_remainder: 3,
});
const buildBytes = await readFile(buildPath);
const buildSha = sha(buildBytes);
assert.equal(buildSha, 'f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c');
const build = JSON.parse(buildBytes).contracts;
const app = new Interface(build['contracts/AGIJobManager.sol'].AGIJobManager.abi);
const token = new Interface(build['contracts/test/MockERC20.sol'].MockERC20.abi);
const opening = await fromFile(join(out, 'opening.json'));
const openingSha = sha(await readFile(join(out, 'opening.json')));
const accounts = {...opening.roles, manager: opening.manager};
const genesisJson = await readFile(join(out, 'genesis.json'));
const genesis = JSON.parse(genesisJson);
assert.equal(genesis.config.osakaTime, 0);
assert.equal(genesis.config.bogotaTime, undefined);
assert.equal(genesis.config.amsterdamTime, undefined);
const genesisSha = sha(genesisJson);
const provider = new JsonRpcProvider(endpoint, 1337, {batchMaxCount: 32, batchStallTime: 0, staticNetwork: true});
const rpc = (method, args = []) => provider.send(method, args);
const liabilityNames = ['lockedEscrow', 'lockedAgentBonds', 'lockedValidatorBonds', 'lockedDisputeBonds', 'lockedClaims'];
const authRoles = ['employer','agent',...plan.reviewers];
const normalize = value => typeof value === 'bigint' ? value.toString() : value;
const batchSize = 32;
const resourceSeconds = Number(process.env.SOVEREIGN_LAB_MAX_SECONDS || '1200');
assert(Number.isSafeInteger(resourceSeconds) && resourceSeconds > 0 && resourceSeconds <= 86400);
const resourceGuard = await setupGuard(work, planSha, mode, plan.resource_envelope);
const workStarted = performance.now();
const deadline = workStarted + resourceSeconds * 1000;
const checkBudget = () => assert(performance.now() < deadline, 'lab monitoring bound reached after retained checkpoint');

const jobFor = i => {
    const id = plan.starting_next_job_id + i;
    const s = String(id).padStart(7, '0');
    return {
        id, spec: 'urn:sov:job:' + s, delivery: 'urn:sov:work:' + s,
        payout: plan.funding.payout_origin_micro_units + i % plan.funding.payout_cycle,
        cancelled: i % plan.funding.cancel_cycle === plan.funding.zero_based_cancel_remainder,
    };
};
const step = (actor, method, args, event, job, expected = 1) => ({actor, method, args, event, job, expected});
function* batches(phase) {
    if (phase === 'fund') {
        for (let i = 0; i < plan.population; i += batchSize) {
            yield Array.from({length: Math.min(batchSize,plan.population-i)}, (_, k) => {
                const job = jobFor(i+k);
                return step('employer', 'createJob',
                    [job.spec, job.payout, plan.assignment_timeout_seconds, plan.details], 'JobCreated', job.id);
            });
        }
    } else {
        let wave = [];
        for (let i = plan.funding.zero_based_cancel_remainder; i < plan.population; i += plan.funding.cancel_cycle) {
            const job = jobFor(i);
            wave.push(step('employer', 'cancelJob', [job.id], 'JobCancelled', job.id));
            if (wave.length === batchSize) { yield wave; wave = []; }
        }
        if (wave.length) yield wave;
        wave = [];
        for (let i = 0; i < plan.population; i++) {
            const job = jobFor(i);
            if (job.cancelled) continue;
            wave.push(job);
            if (wave.length === plan.max_assigned_per_wave) { yield* workWave(wave); wave = []; }
        }
        if (wave.length) yield* workWave(wave);
    }
}
function* workWave(jobs) {
    yield jobs.flatMap(job => [
        step('agent', 'applyForJob', [job.id, '', []], 'JobApplied', job.id),
        step('agent', 'requestJobCompletion', [job.id, job.delivery], 'JobCompletionRequested', job.id),
    ]);
    for (const actor of plan.reviewers) {
        yield jobs.map(job => step(actor, 'validateJob', [job.id, '', []], 'JobValidated', job.id));
    }
    yield jobs.map(job => step('employer', 'acceptJob', [job.id], 'JobAccepted', job.id));
}

async function blockAt(number) {
    const block = await rpc('eth_getBlockByNumber', [number === 'latest' ? number : ethers.toQuantity(number), false]);
    assert(block?.hash && block.stateRoot);
    return {height: Number(BigInt(block.number)), hash: block.hash, state_root: block.stateRoot,
        unix_seconds: Number(BigInt(block.timestamp))};
}
async function read(iface, target, method, args, anchor) {
    const result = await rpc('eth_call', [{to: target, data: iface.encodeFunctionData(method, args)},
        {blockHash: anchor.hash, requireCanonical: true}]);
    return iface.decodeFunctionResult(method, result).map(normalize);
}
const at = (method, args, anchor) => read(app, accounts.manager, method, args, anchor);
const valueAt = async (method, anchor) => (await at(method, [], anchor))[0];
async function snapshot(anchor) {
    const balances = Object.fromEntries(await Promise.all(Object.entries(accounts).map(async ([name, address]) =>
        [name, (await read(token, opening.token, 'balanceOf', [address], anchor))[0]])));
    const liabilities = Object.fromEntries(await Promise.all(liabilityNames.map(async name => [name, await valueAt(name, anchor)])));
    const supply = (await read(token, opening.token, 'totalSupply', [], anchor))[0];
    assert.equal(Object.values(balances).reduce((sum, x) => sum + BigInt(x), 0n), BigInt(supply));
    assert.equal(Object.values(liabilities).reduce((sum, x) => sum + BigInt(x), 0n), BigInt(balances.manager));
    const nextJobId = await valueAt('nextJobId', anchor);
    const nextTokenId = await valueAt('nextTokenId', anchor);
    return {anchor, balances, liabilities, supply, nextJobId, nextTokenId};
}
async function* jobRows(phase, anchor) {
    let tokenId = plan.starting_next_token_id;
    for (let i = 0; i < plan.population; i += 16) {
        checkBudget();
        if (i % 512 === 0 && resourceGuard) await resourceGuard('checkpoint-readback', anchor.height);
        const views = Array.from({length: Math.min(16, plan.population - i)}, (_, k) => {
            const job = jobFor(i+k);
            return [job, !job.cancelled ? tokenId++ : null];
        });
        const rows = await Promise.all(views.map(async ([job, tokenId]) => {
            if (phase === 'terminal' && job.cancelled) {
                await assert.rejects(at('getJobCore', [job.id], anchor), error =>
                    JSON.stringify(error).toLowerCase().includes(app.getError('JobNotFound').selector));
                return {id: job.id, state: 'cancelled'};
            }
            const core = await at('getJobCore', [job.id], anchor);
            assert.equal(core[0].toLowerCase(), accounts.employer.toLowerCase());
            assert.equal(BigInt(core[2]), BigInt(job.payout));
            assert.equal(BigInt(core[3]), BigInt(plan.assignment_timeout_seconds));
            assert.equal(core[5], phase === 'terminal');
            assert.equal(core[6], false);
            assert.equal(core[7], false);
            if (phase === 'funded') {
                assert.equal(core[1], ZeroAddress);
                assert.equal(core[4], '0');
            } else {
                assert.equal(core[1].toLowerCase(), accounts.agent.toLowerCase());
                const got = await at('getJobValidation', [job.id], anchor);
                assert.equal(got[0], true);
                assert.equal(got[1], '3');
            }
            const spec = (await at('getJobSpecURI', [job.id], anchor))[0];
            assert.equal(spec, job.spec);
            if (phase === 'funded') return {id: job.id, state: 'funded', core, spec};
            const owner = (await at('ownerOf', [tokenId], anchor))[0];
            const uri = (await at('tokenURI', [tokenId], anchor))[0];
            assert.equal(owner.toLowerCase(), accounts.employer.toLowerCase());
            assert.equal((await at('getJobCompletionURI', [job.id], anchor))[0], job.delivery);
            assert.equal(uri, 'ipfs://' + job.delivery);
            return {id: job.id, state: 'settled', core, spec, token_id: tokenId, owner, uri};
        }));
        yield* rows;
    }
}

function expected(phase) {
    const balances = Object.fromEntries(Object.entries(opening.terminal.balances).map(([key, val]) => [key, BigInt(val)]));
    let supply = BigInt(opening.terminal.totalSupply);
    if (fundedOnly && phase === 'funded') {
        const topup = BigInt(capitalization.governor_mint_to_employer_micro_units);
        balances.employer += topup;
        supply += topup;
    }
    let nextTokenId = plan.starting_next_token_id;
    for (let i = 0; i < plan.population; i++) {
        const job = jobFor(i);
        const payout = BigInt(job.payout);
        if (phase === 'funded') {
            balances.employer -= payout;
            balances.manager += payout;
        } else if (phase === 'terminal' && !job.cancelled) {
            nextTokenId++;
            const validator = payout * BigInt(plan.validation_reward_percent) / 100n / 3n;
            const wallet30 = payout * 30n / 100n;
            const wallet10 = payout * 10n / 100n;
            for (const reviewer of plan.reviewers) balances[reviewer] += validator;
            balances.employer -= payout;
            balances.agent += payout - wallet30 - wallet10 - validator * 3n;
            balances.recipient30 += wallet30;
            balances.recipient10 += wallet10;
        }
    }
    const liabilities = Object.fromEntries(liabilityNames.map(name => [name, name === 'lockedEscrow' ? balances.manager.toString() : '0']));
    return {balances: Object.fromEntries(Object.entries(balances).map(([role, amount]) => [role, amount.toString()])),
        supply: String(supply), liabilities,
        nextTokenId: String(nextTokenId), nextJobId: String(plan.starting_next_job_id + (phase === 'opening' ? 0 : plan.population))};
}
const checkpointPath = phase => join(out, phase + '-checkpoint.json');
async function makeCheckpoint(phase, anchor) {
    assert.deepEqual(await blockAt(anchor.height), anchor);
    const measured = await snapshot(anchor);
    const {anchor: ignored, ...economics} = measured;
    assert.deepEqual(economics, expected(phase));
    const checkpoint = {schema: 'sovereign.agijobmanager-transcendence-geth-checkpoint.v1', phase, plan_sha256: planSha,
        manager: opening.manager, token: opening.token, ...measured};
    if (phase === 'funded' && streamlined) {
        return {...checkpoint, jobs_stream: await streamJobRows(join(out, 'funded-jobs.ndjson'),
            jobRows(phase, anchor), mode, plan.population)};
    }
    const jobs = [];
    if (phase !== 'opening') for await (const job of jobRows(phase, anchor)) jobs.push(job);
    return {...checkpoint, jobs};
}
async function verifyTx(action, receipt) {
    const accepted = Number(BigInt(receipt.status));
    assert.equal(accepted, action.expected);
    const calldata = app.encodeFunctionData(action.method, action.args);
    const hashedInput = sha(Buffer.from(calldata.slice(2), 'hex'));
    const tx = await rpc('eth_getTransactionByHash', [receipt.transactionHash]);
    assert(tx && tx.hash === receipt.transactionHash && tx.blockHash === receipt.blockHash);
    assert.equal(tx.from.toLowerCase(), accounts[action.actor].toLowerCase());
    assert.equal(tx.to.toLowerCase(), accounts.manager.toLowerCase());
    assert.equal(tx.input, calldata);
    assert.equal(BigInt(tx.value), 0n);
    if (accepted === 0) {
        assert.deepEqual(receipt.logs, []);
        return {action, hash: receipt.transactionHash, input_sha256: hashedInput,
            height: Number(BigInt(receipt.blockNumber)), block_hash: receipt.blockHash,
            index: Number(BigInt(receipt.transactionIndex)), gas: BigInt(receipt.gasUsed).toString(),
            fee_wei: (BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice)).toString(), logs: []};
    }
    const logs = receipt.logs.filter(log => log.address.toLowerCase() === accounts.manager.toLowerCase());
    const event = logs.map(log => app.parseLog(log)).find(log => log?.name === action.event);
    assert(event, action.event);
    assert.equal(event.args[0], BigInt(action.job));
    if (action.method === 'createJob') {
        assert.equal(event.args[1], action.args[0]);
        assert.equal(event.args[2], BigInt(action.args[1]));
        assert.equal(event.args[3], BigInt(action.args[2]));
    }
    if (action.method === 'validateJob') assert.equal(event.args[1].toLowerCase(), tx.from.toLowerCase());
    const tokenTransfers = receipt.logs.filter(log => log.address.toLowerCase() === opening.token.toLowerCase())
        .map(log => token.parseLog(log)).filter(log => log?.name === 'Transfer');
    if (action.method === 'createJob' || action.method === 'cancelJob') {
        const from = action.method === 'createJob' ? accounts.employer : accounts.manager;
        const to = action.method === 'createJob' ? accounts.manager : accounts.employer;
        assert.equal(tokenTransfers.length, 1);
        const transfer = tokenTransfers[0];
        assert.equal(transfer.args.from.toLowerCase(), from.toLowerCase());
        assert.equal(transfer.args.to.toLowerCase(), to.toLowerCase());
        assert.equal(transfer.args.value, BigInt(jobFor(action.job-plan.starting_next_job_id).payout));
    }
    return {action, hash: receipt.transactionHash, input_sha256: hashedInput,
        height: Number(BigInt(receipt.blockNumber)), block_hash: receipt.blockHash,
        index: Number(BigInt(receipt.transactionIndex)), gas: BigInt(receipt.gasUsed).toString(),
        fee_wei: (BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice)).toString(), logs: receipt.logs};
}
async function maybeReceipt(hash) {
    try { return await rpc('eth_getTransactionReceipt', [hash]); } catch (error) {
        if (!JSON.stringify(error).includes('transaction indexing is in progress')) throw error;
        return null;
    }
}
async function awaitReceipt(hash) {
    const end = Math.min(deadline, performance.now() + 25000);
    while (performance.now() < end) {
        const receipt = await maybeReceipt(hash);
        if (receipt) return receipt;
        await setTimeout(25);
    }
    throw Error('temporarily missing receipt for signed hash ' + hash);
}
async function broadcast(raw, hash) {
    if (await maybeReceipt(hash)) return;
    try {
        assert.equal(await rpc('eth_sendRawTransaction', [raw]), hash);
    } catch (error) {
        if (!JSON.stringify(error).match(/already known|nonce too low/)) throw error;
    }
}
const recoveryPlanPath = join(out, 'allowance-recovery-plan.json');
const recoveryPlan = await getOptional(recoveryPlanPath);
const recoveryPlanSha = recoveryPlan ? sha(await readFile(recoveryPlanPath)) : null;
const recoveryReceiptPath = join(out, 'allowance-recovery-receipt.json');
async function recoverWindow(plan, actions, wallet, originalPending) {
    assert.equal(plan.schema, 'sovereign.agijobmanager-transcendence-allowance-recovery.v1');
    assert.equal(plan.plan_sha256, planSha);
    assert.equal(plan.genesis_configuration_sha256, genesisSha);
    assert.equal(plan.app, accounts.manager);
    assert.equal(plan.token, opening.token);
    assert.equal(plan.agent.role, 'agent');
    assert.equal(plan.agent.address, accounts.agent);
    assert.equal(plan.agent.authorization_method, 'increaseAllowance');
    const before = await blockAt(plan.anchor.height);
    assert.equal(before.hash, plan.anchor.hash);
    assert.equal(before.state_root, plan.anchor.state_root);
    const allowance = (role, anchor) => read(token, opening.token, 'allowance', [accounts[role], accounts.manager], anchor);
    assert.deepEqual(await allowance('agent', before), [plan.agent.old_allowance_micro_units]);
    const balance = (await read(token, opening.token, 'balanceOf', [accounts.agent], before))[0];
    assert.equal(balance, plan.agent.balance_micro_units);
    const retries = [];
    const existing = [];
    const failures = [];
    const seen = new Set();
    let firstMissingAssignment = Infinity;
    for (const item of plan.retained_exact_window) {
        const action = actions[existing.length];
        assert.deepEqual(item.action, action);
        assert([0, 1].includes(item.status) && !seen.has(item.hash));
        seen.add(item.hash);
        const receipt = await maybeReceipt(item.hash);
        assert(receipt && Number(BigInt(receipt.blockNumber)) <= before.height);
        const checked = await verifyTx({...action, expected: item.status}, receipt);
        existing.push(item.status === 1 ? checked : null);
        if (item.status === 0) {
            failures.push(checked);
            retries.push([action, existing.length-1]);
            if (action.method === 'applyForJob') firstMissingAssignment = Math.min(firstMissingAssignment, action.job);
        }
    }
    assert.equal(existing.length, actions.length);
    assert(firstMissingAssignment < Infinity && retries.length > 0);
    let outstanding = 0n;
    let count = 0;
    for (let i = firstMissingAssignment-planSchemaStartingId(); i < planPopulation(); i++) {
        const job = jobFor(i);
        if (!job.cancelled) { outstanding += BigInt(job.payout); count++; }
    }
    assert.equal(String(outstanding), plan.agent.required_remaining_bonds_micro_units);
    assert.equal(count, plan.agent.assignments_remaining);
    const delta = outstanding - BigInt(plan.agent.old_allowance_micro_units);
    assert(delta > 0n && String(delta) === plan.agent.additional_allowance_micro_units);
    for (const role of authRoles) {
        const historicalNonce = await rpc('eth_getTransactionCount', [accounts[role], {blockHash: before.hash, requireCanonical: true}]);
        assert.equal(Number(BigInt(historicalNonce)), plan.confirmed_nonces[role]);
        if (plan.reviewers[role]) {
            const [actual] = await allowance(role, before);
            assert.equal(actual, plan.reviewers[role].allowance);
            assert(BigInt(actual) >= BigInt(plan.reviewers[role].required_remaining_bonds_micro_units));
        }
    }
    const data = token.encodeFunctionData('increaseAllowance', [accounts.manager, delta]);
    const publicResult = await getOptional(recoveryReceiptPath);
    const canSubmit = mode === 'apply' && originalPending !== null && publicResult === null;
    if (!canSubmit) assert(publicResult, 'Recovery readback requires a retained receipt');
    if (originalPending) {
        assert.deepEqual(originalPending.raw.map(raw => keccak256(raw)), plan.retained_exact_window.map(entry => entry.hash));
    }
    const intent = join(work, 'allowance-recovery-intents.json');
    const deferred = canSubmit ? await getOptional(intent) : null;
    let approvalHash = publicResult?.approval.hash || deferred?.approvalHash;
    if (!approvalHash) {
        assert(canSubmit);
        for (const role of authRoles) {
            for (const blockTag of ['latest', 'pending']) {
                const nonce = await rpc('eth_getTransactionCount', [accounts[role], blockTag]);
                assert.equal(Number(BigInt(nonce)), plan.confirmed_nonces[role]);
            }
        }
        const raw = await wallet.signTransaction({to: opening.token, data, type: 0, chainId: 1337,
            nonce: plan.confirmed_nonces.agent, gasLimit: 100000n, gasPrice: BigInt(await rpc('eth_gasPrice'))});
        approvalHash = keccak256(raw);
        await put(intent, {approvalHash, approvalRaw: raw});
        await broadcast(raw, approvalHash);
    } else if (canSubmit && deferred?.approvalRaw) {
        await broadcast(deferred.approvalRaw, approvalHash);
    }
    const approval = await awaitReceipt(approvalHash);
    assert.equal(approval.status, '0x1');
    const tx = await rpc('eth_getTransactionByHash', [approvalHash]);
    assert.equal(tx.input, data);
    assert.equal(tx.from.toLowerCase(), accounts.agent.toLowerCase());
    assert.equal(tx.to.toLowerCase(), opening.token.toLowerCase());
    assert.equal(Number(BigInt(tx.nonce)), plan.confirmed_nonces.agent);
    const approvalAnchor = await blockAt(Number(BigInt(approval.blockNumber)));
    assert.equal(approvalAnchor.hash, approval.blockHash);
    assert.deepEqual(await allowance('agent', approvalAnchor), [String(outstanding)]);
    const event = approval.logs.map(log => token.parseLog(log)).find(entry => entry?.name === 'Approval');
    assert(event && event.args.owner.toLowerCase() === accounts.agent.toLowerCase());
    assert.equal(event.args.spender.toLowerCase(), accounts.manager.toLowerCase());
    assert.equal(event.args.value, outstanding);
    let retryHashes = publicResult?.retries.map(entry => entry.hash) || deferred?.retryHashes;
    if (!retryHashes) {
        assert(canSubmit);
        const nonce = Number(BigInt(await rpc('eth_getTransactionCount', [accounts.agent, 'pending'])));
        assert.equal(nonce, plan.confirmed_nonces.agent + 1);
        const price = BigInt(await rpc('eth_gasPrice'));
        const retryRaw = await Promise.all(retries.map(([action], i) => wallet.signTransaction({
            to: accounts.manager, data: app.encodeFunctionData(action.method, action.args), type: 0, chainId: 1337,
            nonce: nonce + i, gasLimit: 400000n, gasPrice: price,
        })));
        retryHashes = retryRaw.map(raw => keccak256(raw));
        await put(intent, {approvalHash, retryHashes, retryRaw});
        await Promise.all(retryRaw.map((raw, i) => broadcast(raw, retryHashes[i])));
    } else if (canSubmit && deferred?.retryRaw) {
        await Promise.all(deferred.retryRaw.map((raw, i) => broadcast(raw, retryHashes[i])));
    }
    assert.equal(retryHashes.length, retries.length);
    const retryRecords = await Promise.all(retries.map(async ([action, i], index) => {
        const receipt = await awaitReceipt(retryHashes[index]);
        const result = await verifyTx(action, receipt);
        existing[i] = result;
        return result;
    }));
    const recovered = {schema: 'sovereign.agijobmanager-transcendence-allowance-recovery-receipt.v1',
        plan_sha256: recoveryPlanSha, status: 'PASS_SAME_MANAGER_BOUNDED_ALLOWANCE_REPAIR',
        approval: {hash: approvalHash, anchor: approvalAnchor, added: String(delta), total: String(outstanding),
            gas: BigInt(approval.gasUsed).toString(), fee_wei: (BigInt(approval.gasUsed) * BigInt(approval.effectiveGasPrice)).toString()},
        failures, retries: retryRecords, fulfilled_original_actions: existing.length - failures.length};
    if (publicResult) assert.deepEqual(recovered, publicResult);
    else {
        assert(canSubmit);
        await put(recoveryReceiptPath, recovered);
    }
    return existing;
}
const planSchemaStartingId = () => plan.starting_next_job_id;
const planPopulation = () => plan.population;
async function signedWindow(phase, index, actions, wallet) {
    const cache = join(work, 'pending-window.json');
    const batchesDir = join(out, 'batches');
    const file = join(batchesDir, phase + '-' + String(index).padStart(8, '0') + '.json');
    const previous = await getOptional(file);
    const recoveryWindow = phase === 'terminal' && recoveryPlan?.terminal_window === index;
    async function verify(records) {
        return Promise.all(actions.map(async (action, i) => {
            const response = await maybeReceipt(records[i].hash);
            assert(response, records[i].hash);
            return verifyTx(action, response);
        }));
    }
    if (previous) {
        const observedActions = previous.records.map(row => row.action);
        assert.deepEqual(observedActions, actions);
        if (mode === 'verify') {
            assert.deepEqual(await verify(previous.records), previous.records);
            if (recoveryWindow) {
                assert.deepEqual(await recoverWindow(recoveryPlan, actions, null, null), previous.records);
            }
        }
        if (mode === 'apply') {
            const retained = await getOptional(cache);
            if (retained?.phase === phase && retained.index === index) {
                const recovery = recoveryWindow ? {
                    originalHashes: recoveryPlan.retained_exact_window.map(entry => entry.hash),
                    read: () => recoverWindow(recoveryPlan, actions, null, null),
                } : null;
                await verifyRetainedWindow(retained, previous.records, {
                    planSha, genesisSha, actions, hashRaw: keccak256, recovery,
                });
                await put(cache, {phase: null});
            }
        }
        return previous.records;
    }
    assert.equal(mode, 'apply');
    checkBudget();
    assert(actions.length <= batchSize && actions.every(a => a.actor === actions[0].actor));
    const began = performance.now();
    let pending = await getOptional(cache);
    if (pending && pending.phase !== null) {
        assert.equal(pending.plan_sha256, planSha);
        assert.equal(pending.config_genesis_sha256, genesisSha);
        assert.deepEqual([pending.phase, pending.index, pending.actions], [phase, index, actions]);
    } else {
        const starts = BigInt(await rpc('eth_getTransactionCount', [wallet.address, 'pending']));
        const price = BigInt(await rpc('eth_gasPrice'));
        const gas = {createJob: 350000n, cancelJob: 350000n, applyForJob: 350000n, requestJobCompletion: 400000n,
            validateJob: 600000n, acceptJob: 1400000n};
        const raw = await Promise.all(actions.map((action, i) => wallet.signTransaction({
            to: accounts.manager, data: app.encodeFunctionData(action.method, action.args), type: 0,
            chainId: 1337, nonce: Number(starts) + i, gasPrice: price, gasLimit: gas[action.method],
        })));
        pending = {plan_sha256: planSha, config_genesis_sha256: genesisSha, phase, index, actions, raw};
        await put(cache, pending);
    }
    if (recoveryWindow) {
        const records = await recoverWindow(recoveryPlan, actions, wallet, pending);
        await put(file, {elapsed_ms: performance.now() - began, records});
        await put(cache, {phase: null});
        return records;
    }
    const hashes = pending.raw.map(raw => keccak256(raw));
    await Promise.all(pending.raw.map(async (raw, i) => {
        if (await maybeReceipt(hashes[i])) return;
        await broadcast(raw, hashes[i]);
    }));
    const records = await Promise.all(hashes.map(async (hash, i) => verifyTx(actions[i], await awaitReceipt(hash))));
    await put(file, {elapsed_ms: performance.now() - began, records});
    await put(cache, {phase: null});
    return records;
}
async function phaseRun(phase, wallets, initialHeight) {
    let index = 0;
    let receipts = 0;
    let gas = 0n;
    let fees = 0n;
    let lastHeight = initialHeight;
    for (const actions of batches(phase)) {
        checkBudget();
        if (resourceGuard) await resourceGuard(phase + '-receipt-window', lastHeight);
        const wallet = wallets?.[actions[0].actor];
        const rows = await signedWindow(phase, index++, actions, wallet);
        for (const row of rows) {
            assert(row.height >= lastHeight);
            lastHeight = row.height;
            receipts++;
            gas += BigInt(row.gas);
            fees += BigInt(row.fee_wei);
        }
        if (index % 25 === 0) console.log(phase, 'checkpointed', receipts, 'receipts to', lastHeight);
    }
    return {height: lastHeight, receipts, gas: gas.toString(), fee_wei: fees.toString()};
}
async function handleCapitalization(start, wallets) {
    if (resourceGuard) await resourceGuard('capitalization-intent', start.height);
    let requiredEscrow = 0n;
    for (let i = 0; i < plan.population; i++) requiredEscrow += BigInt(jobFor(i).payout);
    const original = await snapshot(start);
    const [oldAllowance] = await read(token, opening.token, 'allowance', [accounts.employer, accounts.manager], start);
    const capital = planCapitalization(requiredEscrow, original, oldAllowance);
    assert.deepEqual(capitalization, capital.descriptor);
    const plannedOperations = await Promise.all(capital.operations.map(async ({role, method, amount}) => {
        const target = method === 'mint' ? accounts.employer : accounts.manager;
        const calldata = token.encodeFunctionData(method, [target, amount]);
        const nonce = await rpc('eth_getTransactionCount', [accounts[role], {blockHash: start.hash, requireCanonical: true}]);
        return {from: accounts[role], role, calldata, nonce: Number(BigInt(nonce))};
    }));
    const binding = {schema: 'sovereign.agijobmanager-transcendence-capitalization-binding.v1',
        plan_sha256: planSha, opening: start, token: opening.token, manager: accounts.manager,
        genesis_sha256: genesisSha, operations: plannedOperations};
    const bindingPath = join(out, 'capitalization-binding.json');
    const retainedBinding = await getOptional(bindingPath);
    if (retainedBinding) assert.deepEqual(retainedBinding, binding);
    else {
        assert.equal(mode, 'apply');
        await put(bindingPath, binding);
    }
    const capitalizationPath = join(out, 'capitalization-receipt.json');
    const previous = await getOptional(capitalizationPath);
    const intentPath = join(work, 'capitalization-intents.json');
    let intents = mode === 'apply' ? await getOptional(intentPath) : null;
    if (mode === 'apply' && plannedOperations.length && !previous && !intents) {
        for (const action of plannedOperations) {
            for (const state of ['latest', 'pending']) {
                assert.equal(Number(BigInt(await rpc('eth_getTransactionCount', [action.from,state]))), action.nonce);
            }
        }
        const gasPrice = BigInt(await rpc('eth_gasPrice'));
        intents = await Promise.all(plannedOperations.map(async action => {
            const raw = await wallets[action.role].signTransaction({chainId: 1337, type: 0, gasPrice, gasLimit: 150000n,
                to: opening.token, data: action.calldata, nonce: action.nonce});
            return {raw, hash: keccak256(raw)};
        }));
        await put(intentPath, intents);
    }
    if (previous) {
        assert.equal(previous.signed_receipts.length, plannedOperations.length);
    } else if (plannedOperations.length) {
        assert.equal(intents?.length, plannedOperations.length);
    }
    const rows = [];
    for (const [i, action] of plannedOperations.entries()) {
        const hash = previous?.signed_receipts[i].hash || intents[i].hash;
        if (mode === 'apply' && !previous) await broadcast(intents[i].raw, hash);
        const receipt = await awaitReceipt(hash);
        const transaction = await rpc('eth_getTransactionByHash', [hash]);
        assert.equal(receipt.status, '0x1');
        assert.equal(transaction.blockHash, receipt.blockHash);
        assert.equal(transaction.from.toLowerCase(), action.from.toLowerCase());
        assert.equal(transaction.to.toLowerCase(), opening.token.toLowerCase());
        assert.equal(transaction.input, action.calldata);
        assert.equal(Number(BigInt(transaction.nonce)), action.nonce);
        const anchor = await blockAt(Number(BigInt(receipt.blockNumber)));
        assert.equal(anchor.hash, receipt.blockHash);
        const [event] = receipt.logs.filter(log => log.address.toLowerCase() === opening.token.toLowerCase())
            .map(log => token.parseLog(log));
        if (capital.operations[i].method === 'mint') {
            assert.equal(event.name, 'Transfer');
            assert.equal(event.args.from, ZeroAddress);
            assert.equal(event.args.to.toLowerCase(), accounts.employer.toLowerCase());
            assert.equal(event.args.value, capital.operations[i].amount);
        } else {
            assert.equal(event.name, 'Approval');
            assert.equal(event.args.owner.toLowerCase(), accounts.employer.toLowerCase());
            assert.equal(event.args.spender.toLowerCase(), accounts.manager.toLowerCase());
            assert.equal(event.args.value, BigInt(capital.employerAllowance));
        }
        rows.push({action, hash, anchor, logs: receipt.logs, gas: BigInt(receipt.gasUsed).toString(),
            fee_wei: (BigInt(receipt.gasUsed) * BigInt(receipt.effectiveGasPrice)).toString()});
    }
    const anchor = rows.at(-1)?.anchor ?? start;
    const fundedOpening = await snapshot(anchor);
    const byRole = {...original.balances, employer: capital.employerBalance};
    assert.deepEqual(fundedOpening.balances, byRole);
    assert.equal(fundedOpening.supply, String(capitalization.expected_supply_micro_units));
    assert.equal(fundedOpening.nextJobId, original.nextJobId);
    assert.equal(fundedOpening.nextTokenId, original.nextTokenId);
    assert.deepEqual(fundedOpening.liabilities, original.liabilities);
    assert.deepEqual(await read(token, opening.token, 'allowance', [accounts.employer, accounts.manager], anchor), [capital.employerAllowance]);
    const checkpoint = {schema: 'sovereign.agijobmanager-transcendence-capitalization-receipt.v1',
        status: 'PASS_BOUNDED_MOCK_CAPITALIZATION_AND_ALLOWANCE', plan_sha256: planSha,
        manager: accounts.manager, token: opening.token, ...fundedOpening, signed_receipts: rows};
    if (previous) assert.deepEqual(previous, checkpoint);
    else {
        assert.equal(mode, 'apply');
        await put(capitalizationPath, checkpoint);
    }
    return checkpoint;
}
const wallets = mode === 'apply' ? Object.fromEntries(Object.entries(await fromFile(join(work, 'disposable-role-wallets.json')))
    .map(([role, key]) => [role, new Wallet(key)])) : null;
try {
    for (const role of authRoles) if (wallets) assert.equal(wallets[role].address, accounts[role]);
    assert.equal(await rpc('eth_chainId'), '0x539');
    assert.match(await rpc('web3_clientVersion'), /^Geth\/v1\.17\.11-stable-8f1cb155/);
    const start = await blockAt(opening.height);
    assert.equal(start.hash, opening.head);
    assert.equal(start.state_root, opening.stateRoot);
    assert(opening.terminal.runtimeChecked.verified);
    if (mode === 'verify') {
        for (const reported of opening.transactions) {
            const observed = await rpc('eth_getTransactionReceipt', [reported.hash]);
            assert.equal(observed.blockHash, reported.block);
            assert.equal(Number(BigInt(observed.status)), reported.status);
            assert.equal(BigInt(observed.gasUsed), BigInt(reported.gasUsed));
            assert.equal(BigInt(observed.gasUsed) * BigInt(observed.effectiveGasPrice), BigInt(reported.feeWei));
            if (reported.logs) assert.deepEqual(observed.logs, reported.logs);
        }
    }
    const openingCode = await rpc('eth_getCode', [accounts.manager, {blockHash: start.hash, requireCanonical: true}]);
    assert.equal(sha(Buffer.from(openingCode.slice(2), 'hex')), opening.terminal.codeSha256);
    assert.equal(await valueAt('maxActiveJobsPerAgent', start), '3');
    assert.equal(await valueAt('completionReviewPeriod', start), '604800');
    assert.equal(await valueAt('challengePeriodAfterApproval', start), '86400');
    assert.equal(await valueAt('validationRewardPercentage', start), '8');
    await mkdir(join(out, 'batches'), {recursive: true});
    const recordCheckpoint = async (phase, block) => {
        const observed = await makeCheckpoint(phase, block);
        const prior = await getOptional(checkpointPath(phase));
        if (prior) assert.deepEqual(observed, prior);
        else {
            assert.equal(mode, 'apply');
            await put(checkpointPath(phase), observed);
        }
        return observed;
    };
    await recordCheckpoint('opening', start);
    const capitalized = fundedOnly ? await handleCapitalization(start, wallets) : null;
    const fundStarted = performance.now();
    const funding = await phaseRun('fund', wallets, capitalized?.anchor.height || start.height);
    const funded = await recordCheckpoint('funded', await blockAt(funding.height));
    const fundedJobs = funded.jobs_stream?.entries ?? funded.jobs.length;
    console.log('Verified simultaneously funded', fundedJobs,
        'at the same application block, escrow', funded.liabilities.lockedEscrow);
    const fundedElapsed = performance.now() - fundStarted;
    if (fundedOnly) {
        const [remaining] = await read(token, opening.token, 'allowance', [accounts.employer, accounts.manager], funded.anchor);
        const expectedRemaining = BigInt(capitalization.opening_employer_allowance_micro_units)
            + BigInt(capitalization.employer_increase_manager_allowance_micro_units)
            - BigInt(capitalization.required_escrow_micro_units);
        assert.equal(remaining, String(expectedRemaining));
        const summary = {schema: 'sovereign.agijobmanager-transcendence-geth-result.v1',
            status: mode === 'apply' ? 'PASS_LOCAL_GETH_FUNDED_ONLY' : 'PASS_FRESH_GETH_FUNDED_ONLY_REPLAY',
            plan_sha256: planSha, application_commit: plan.application_commit, build_sha256: buildSha, opening_sha256: openingSha,
            genesis_configuration_sha256: genesisSha, genesis: await blockAt(0), manager: opening.manager, token: opening.token,
            funded: funded.anchor, terminal: funded.anchor, lifecycle_terminal: null, population: plan.population,
            funded_escrow: funded.liabilities.lockedEscrow, disposition: null, funding, funded_wall_ms: fundedElapsed,
            checkpoint_sha256: {opening: sha(await readFile(checkpointPath('opening'))),
                capitalization: sha(await readFile(join(out, 'capitalization-receipt.json'))),
                funded: sha(await readFile(checkpointPath('funded')))},
            scope: 'One local Osaka developer node. Terminal field denotes the end of the archive. All registered Jobs remain funded and unassigned.'};
        await put(join(out, mode === 'apply' ? 'receipt.json' : 'restore-receipt.json'), summary);
        console.log(summary.status, fundedJobs, summary.funded_escrow, summary.funded.hash);
    } else {
        const terminalStarted = performance.now();
        const settlement = await phaseRun('terminal', wallets, funding.height);
        const terminal = await recordCheckpoint('terminal', await blockAt(settlement.height));
        const terminalElapsed = performance.now() - terminalStarted;
        const disposition = {settled: terminal.jobs.filter(job => job.state === 'settled').length,
            cancelled: terminal.jobs.filter(job => job.state === 'cancelled').length};
        const checkpointSha = Object.fromEntries(await Promise.all(['opening', 'funded', 'terminal'].map(async phase =>
            [phase, sha(await readFile(checkpointPath(phase)))])));
        const summary = {schema: 'sovereign.agijobmanager-transcendence-geth-result.v1',
            status: mode === 'apply' ? 'PASS_LOCAL_GETH_SAME_INSTANCE' : 'PASS_FRESH_GETH_HISTORY_REPLAY',
            plan_sha256: planSha, application_commit: plan.application_commit, build_sha256: buildSha, opening_sha256: openingSha,
            genesis_configuration_sha256: genesisSha, genesis: await blockAt(0), manager: opening.manager, token: opening.token,
            funded: funded.anchor, terminal: terminal.anchor, population: plan.population, funded_escrow: funded.liabilities.lockedEscrow,
            disposition, checkpoint_sha256: checkpointSha, recovery_plan_sha256: recoveryPlanSha, funding, settlement, funded_wall_ms: fundedElapsed, terminal_wall_ms: terminalElapsed,
            scope: 'One local Osaka developer node. Explicit acceptance or cancellation. No Ethereum consensus, distributed custody, economic value or complete costs.'};
        await put(join(out, mode === 'apply' ? 'receipt.json' : 'restore-receipt.json'), summary);
        console.log(summary.status, JSON.stringify(disposition), terminal.anchor.hash);
    }
} finally {
    provider.destroy();
}
