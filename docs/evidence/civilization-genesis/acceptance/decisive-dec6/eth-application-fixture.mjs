/** Run or read back the preregistered exact-source AGIJobManager workflow on local Geth. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';
import { performance } from 'node:perf_hooks';

const [mode, ethersRoot, endpoint, compiledFile, output, applicationKeys, observer, endpointReceipt] = process.argv.slice(2);
assert(mode === 'execute' || mode === 'pos');
const address = new URL(endpoint);
assert(address.protocol === 'http:' && address.hostname === '127.0.0.1');
const require = createRequire(import.meta.url);
const { Contract, Interface, JsonRpcProvider, Wallet, ZeroAddress, ZeroHash, parseEther } =
    require(resolve(ethersRoot));
const plan = JSON.parse(await readFile(new URL('./freeze.json', import.meta.url)));
const build = JSON.parse(await readFile(compiledFile));
const provider = new JsonRpcProvider(endpoint, undefined, {batchMaxCount: 1});
provider.pollingInterval = 75;
const rpc = (method, params = []) => provider.send(method, params);
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
const fromHex = value => Buffer.from(value.slice(2), 'hex');
const fmt = value => BigInt(value).toString();
const source = 'contracts/AGIJobManager.sol';
const mockSource = 'contracts/test/MockERC20.sol';
const app = build.contracts[source].AGIJobManager;
const mock = build.contracts[mockSource].MockERC20;
const operators = ['governor', 'employer', 'agent', 'reviewer1', 'reviewer2', 'reviewer3', 'recipient30', 'recipient10'];
const users = Object.keys(plan.workload.initial_micro_units);
const work = plan.workload;
const continuation = JSON.parse(await readFile(new URL('./concurrent-plan.json', import.meta.url)));
assert.equal(sha(await readFile(compiledFile)), 'f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c');
const inventory = [];

assert.equal(BigInt(await rpc('eth_chainId')), 1337n);
assert.match(await rpc('web3_clientVersion'), /^Geth\/v1\.17\.11-stable-8f1cb155/);

async function readTerminal(tokenAddress, managerAddress, roles, links) {
    const token = new Contract(tokenAddress, mock.abi, provider);
    const manager = new Contract(managerAddress, app.abi, provider);
    const balances = {};
    for (const role of [...operators, 'manager']) {
        balances[role] = fmt(await token.balanceOf(role === 'manager' ? managerAddress : roles[role]));
    }
    const liabilityFunctions = ['lockedEscrow', 'lockedAgentBonds', 'lockedValidatorBonds', 'lockedDisputeBonds', 'lockedClaims'];
    const liabilities = {};
    for (const name of liabilityFunctions) {
        liabilities[name] = fmt(await manager[name]());
    }
    const accepted = await manager.getJobCore(0);
    await assert.rejects(manager.getJobCore(1), error => error.revert?.name === 'JobNotFound');
    const readback = {
        managerOwner: await manager.owner(), tokenAddress: await manager.usdcToken(),
        ownerOfCompletion0: await manager.ownerOf(0), tokenURI0: await manager.tokenURI(0),
        acceptedJob: Array.from(accepted, x => typeof x === 'bigint' ? fmt(x) : x),
        refundedJob: {id: 1, state: 'deleted as required by the release'},
        validation: Array.from(await manager.getJobValidation(0), x => typeof x === 'bigint' ? fmt(x) : x),
        acceptedJobBonds: Array.from(await manager.getJobBonds(0), x => typeof x === 'bigint' ? fmt(x) : x),
        balances, liabilities, totalSupply: fmt(await token.totalSupply()),
        deadlines: {
            accepted: Array.from(await manager.getJobDeadlines(0), fmt),
            challenge: fmt(await manager.challengePeriodAfterApproval()),
            review: fmt(await manager.completionReviewPeriod()),
        },
        codeSha256: sha(fromHex(await provider.getCode(managerAddress))),
        runtimeChecked: await verifyRuntime(managerAddress, tokenAddress, links),
    };
    assert.equal(readback.managerOwner.toLowerCase(), roles.governor.toLowerCase());
    assert.equal(readback.tokenAddress.toLowerCase(), tokenAddress.toLowerCase());
    assert.equal(readback.ownerOfCompletion0.toLowerCase(), roles.employer.toLowerCase());
    assert.equal(accepted.employer.toLowerCase(), roles.employer.toLowerCase());
    assert.equal(accepted.assignedAgent.toLowerCase(), roles.agent.toLowerCase());
    assert.equal(accepted.payout, BigInt(work.accepted_job.payout_micro_units));
    assert.equal(accepted.completed, true);
    assert.equal(readback.validation[1], '3');
    assert.equal(readback.deadlines.challenge, fmt(work.post_approval_challenge_seconds));
    assert.equal(readback.deadlines.review, fmt(work.completion_review_seconds));
    assert.equal(BigInt(readback.deadlines.accepted[0]) - accepted.assignedAt, BigInt(work.assignment_timeout_seconds));
    assert.deepEqual(Object.values(liabilities), ['0', '0', '0', '0', '0']);
    for (const [role, delta] of Object.entries(work.accepted_job.terminal_delta_micro_units)) {
        assert.equal(BigInt(balances[role]) - BigInt(work.initial_micro_units[role] ?? 0), BigInt(delta), role);
    }
    assert.equal(balances.manager, '0');
    assert.equal(BigInt(readback.totalSupply), Object.values(work.initial_micro_units).reduce((sum, x) => sum + BigInt(x), 0n));
    assert.equal(BigInt(readback.totalSupply), Object.values(balances).reduce((sum, x) => sum + BigInt(x), 0n));
    return readback;
}

function link(template, references, addresses) {
    const chars = Array.from(template);
    for (const [file, libs] of Object.entries(references)) {
        for (const [name, positions] of Object.entries(libs)) {
            const supplied = addresses[file + ':' + name];
            assert(supplied, 'missing linked library');
            for (const item of positions) {
                assert.equal(item.length, 20);
                chars.splice(item.start * 2, 40, ...supplied.slice(2).toLowerCase());
            }
        }
    }
    return chars.join('');
}

async function verifyRuntime(managerAddress, tokenAddress, links) {
    const definition = app.evm.deployedBytecode;
    const expected = Array.from(link(definition.object, definition.linkReferences, links));
    for (const locations of Object.values(definition.immutableReferences)) {
        for (const {start, length} of locations) {
            assert.equal(length, 32);
            expected.splice(start * 2, length * 2, ...tokenAddress.slice(2).toLowerCase().padStart(length * 2, '0'));
        }
    }
    const actual = await provider.getCode(managerAddress);
    assert.equal(actual.toLowerCase(), '0x' + expected.join(''), 'non-relocation byte mismatch in deployed runtime');
    return {verified: true, bytes: fromHex(actual).length};
}

async function waitReceipt(hash) {
    const deadline = Date.now() + 55_000;
    do {
        try {
            const receipt = await rpc('eth_getTransactionReceipt', [hash]);
            if (receipt) return receipt;
        } catch (error) {
            if (error.error?.message !== 'transaction indexing is in progress') throw error;
        }
        await new Promise(done => setTimeout(done, 75));
    } while (Date.now() < deadline);
    throw new Error('receipt timeout for ' + hash);
}

async function send(label, from, to, data, value = 0n, status = 1, gasLimit = 2_000_000n) {
    const start = performance.now();
    const nonce = BigInt(await rpc('eth_getTransactionCount', [from.address, 'pending']));
    const gasPrice = BigInt(await rpc('eth_gasPrice'));
    const raw = await from.signTransaction({ type: 0, chainId: 1337, nonce: Number(nonce), to, data, value, gasLimit, gasPrice });
    const hash = await rpc('eth_sendRawTransaction', [raw]);
    const packet = await waitReceipt(hash);
    const block = await rpc('eth_getBlockByHash', [packet.blockHash, false]);
    inventory.push({
        label, hash, from: from.address, to, inputSha256: sha(fromHex(data)), value: fmt(value),
        status: Number(packet.status), rawBytes: fromHex(raw).length,
        gasUsed: fmt(packet.gasUsed), effectiveGasPrice: fmt(packet.effectiveGasPrice),
        feeWei: fmt(BigInt(packet.gasUsed) * BigInt(packet.effectiveGasPrice)), logs: packet.logs,
        contractAddress: packet.contractAddress, number: fmt(packet.blockNumber), block: packet.blockHash,
        unix: fmt(block.timestamp), wallMs: performance.now() - start,
    });
    assert.equal(Number(packet.status), status, label);
    return packet;
}

async function localFunding(dev, roles) {
    for (const role of operators) {
        const hash = await rpc('eth_sendTransaction', [{from: dev, to: roles[role], value: hexlifyQuantity(parseEther('10'))}]);
        const rec = await waitReceipt(hash);
        assert.equal(rec.status, '0x1');
        inventory.push({label: 'fee prefund ' + role, hash, status: 1, gasUsed: fmt(rec.gasUsed),
                        feeWei: fmt(BigInt(rec.gasUsed) * BigInt(rec.effectiveGasPrice)),
                        number: fmt(rec.blockNumber), block: rec.blockHash});
    }
}

function hexlifyQuantity(number) {
    return '0x' + number.toString(16);
}

async function execute() {
    const dev = await rpc('eth_accounts');
    const keys = mode === 'pos' ? JSON.parse(await readFile(applicationKeys)) : null;
    const wallets = Object.fromEntries(operators.map(role => [role, keys ? new Wallet(keys[role]) : Wallet.createRandom()]));
    const roles = Object.fromEntries(operators.map(role => [role, wallets[role].address]));
    if (mode === 'execute') {
        assert.equal(dev.length, 1, 'expected isolated dev signer only');
        await localFunding(dev[0], roles);
    } else {
        assert.equal(dev.length, 0, 'normal PoS node may not supply a developer signer');
        const expected = JSON.parse(await readFile(endpointReceipt));
        assert.equal(expected.execution[0], endpoint);
        assert.equal(expected.execution[1], observer);
        assert.equal((await rpc('eth_getBlockByNumber', ['0x0', false])).hash, expected.genesis_hash);
        for (const account of Object.values(roles)) assert.equal(await provider.getBalance(account), parseEther('100'));
    }
    const links = {};
    async function deploy(file, name, args = []) {
        const key = file + ':' + name;
        if (links[key]) return links[key];
        const art = build.contracts[file][name];
        const definition = art.evm.bytecode;
        for (const file of Object.keys(definition.linkReferences).sort()) {
            for (const name of Object.keys(definition.linkReferences[file]).sort()) await deploy(file, name);
        }
        const init = '0x' + link(definition.object, definition.linkReferences, links) +
            new Interface(art.abi).encodeDeploy(args).slice(2);
        const receipt = await send('deploy ' + name, wallets.governor, null, init, 0n, 1, 8_000_000n);
        assert(receipt.contractAddress);
        links[key] = receipt.contractAddress;
        return receipt.contractAddress;
    }

    const token = await deploy(mockSource, 'MockERC20');
    const manager = await deploy(source, 'AGIJobManager', [
        token, 'ipfs://', [ZeroAddress, ZeroAddress], Array(4).fill(ZeroHash),
        Array(2).fill(ZeroHash), [roles.recipient30, roles.recipient10], roles.governor,
    ]);
    const tokenABI = new Interface(mock.abi), appABI = new Interface(app.abi);
    const appSend = (role, method, params, expected = 1) =>
        send(role + ' ' + method, wallets[role], manager, appABI.encodeFunctionData(method, params), 0n, expected);
    const tokenSend = (role, method, params) =>
        send(role + ' ' + method, wallets[role], token, tokenABI.encodeFunctionData(method, params));
    for (const role of users) await tokenSend('governor', 'mint', [roles[role], work.initial_micro_units[role]]);
    for (const role of users) await tokenSend(role, 'approve', [manager, work.initial_micro_units[role]]);
    await appSend('governor', 'addAdditionalAgent', [roles.agent]);
    for (const role of ['reviewer1', 'reviewer2', 'reviewer3']) await appSend('governor', 'addAdditionalValidator', [roles[role]]);
    await appSend('governor', 'unpauseIntake', []);
    const accepted = work.accepted_job;
    await appSend('employer', 'createJob', [accepted.spec, accepted.payout_micro_units, work.assignment_timeout_seconds, accepted.details]);
    await appSend('agent', 'applyForJob', [0, '', []]);
    await appSend('agent', 'requestJobCompletion', [0, accepted.delivery]);
    for (const role of ['reviewer1', 'reviewer2', 'reviewer3']) await appSend(role, 'validateJob', [0, '', []]);
    const observedOutstanding = new Contract(manager, app.abi, provider);
    const pending = {
        escrow: fmt(await observedOutstanding.lockedEscrow()),
        agentBonds: fmt(await observedOutstanding.lockedAgentBonds()),
        validatorBonds: fmt(await observedOutstanding.lockedValidatorBonds()),
        deadlines: Array.from(await observedOutstanding.getJobDeadlines(0), fmt),
    };
    await appSend('reviewer1', 'finalizeJob', [0], 0);
    await appSend('agent', 'acceptJob', [0], 0);
    await appSend('employer', 'acceptJob', [0]);
    await appSend('employer', 'acceptJob', [0], 0);
    const canceled = work.refund_job;
    await appSend('employer', 'createJob', [canceled.spec, canceled.payout_micro_units, work.assignment_timeout_seconds, canceled.details]);
    const canceledReceipt = await appSend('employer', 'cancelJob', [1]);
    const decodedTransfers = canceledReceipt.logs
        .filter(log => log.address.toLowerCase() === token.toLowerCase())
        .map(log => tokenABI.parseLog(log));
    assert(decodedTransfers.some(log => log?.name === 'Transfer' &&
        log.args.from.toLowerCase() === manager.toLowerCase() &&
        log.args.to.toLowerCase() === roles.employer.toLowerCase() && log.args.value === 1n));
    await appSend('employer', 'cancelJob', [1], 0);
    const terminal = await readTerminal(token, manager, roles, links);
    const block = await rpc('eth_getBlockByNumber', ['latest', false]);
    const fees = inventory.reduce((sum, item) => sum + BigInt(item.feeWei), 0n);
    const original = {status: 'PASS_ORIGINAL_APPLIED', roles, links, token, manager, pending, head: block.hash,
        stateRoot: block.stateRoot, height: fmt(block.number), feesWei: fmt(fees), terminal, transactions: [...inventory]};
    await writeFile(output + '.original.json', JSON.stringify(original, null, 2) + '\n', {flag: 'wx'});
    const later = await runContinuation(wallets, roles, token, manager, appSend);
    return {status: 'PASS_LOCAL_APPLICATION_CONTINUATION',
        scope: 'Isolated valueless execution. Job lifetimes overlap. Calls are submitted in prospectively fixed order.',
        client_mode: mode, original, continuation: later, application_terminal_block: later.terminal_block};
}

const gethPath = 'http://127.0.0.1';
const reserveMethods = ['lockedEscrow', 'lockedAgentBonds', 'lockedValidatorBonds', 'lockedDisputeBonds', 'lockedClaims'];
let observerClient;
if (mode === 'pos') {
    assert.equal(new URL(observer).hostname, new URL(gethPath).hostname);
    observerClient = new JsonRpcProvider(observer, undefined, {batchMaxCount: 1});
}

async function aState(client, roles, token, manager, hash) {
    const appAbi = new Interface(app.abi), tokenAbi = new Interface(mock.abi);
    const view = async (abi, address, method, params = []) => {
        const value = await client.send('eth_call', [{to: address, data: abi.encodeFunctionData(method, params)},
            {blockHash: hash, requireCanonical: true}]);
        return abi.decodeFunctionResult(method, value)[0];
    };
    const rows = [];
    for (const [role, account] of Object.entries({...roles, manager})) {
        rows.push([role, fmt(await view(tokenAbi, token, 'balanceOf', [account]))]);
    }
    const liabilities = [];
    for (const name of reserveMethods) liabilities.push([name, fmt(await view(appAbi, manager, name))]);
    const supply = fmt(await view(tokenAbi, token, 'totalSupply'));
    assert.equal(rows.reduce((sum, [, balance]) => sum + BigInt(balance), 0n), BigInt(supply));
    assert.equal(liabilities.reduce((sum, [, value]) => sum + BigInt(value), 0n), BigInt(Object.fromEntries(rows).manager));
    return {balances: Object.fromEntries(rows), liabilities: Object.fromEntries(liabilities), supply};
}

async function doubleReceipt(row) {
    if (!observerClient) return;
    const until = Date.now() + 45000;
    while (Date.now() < until) {
        const got = await observerClient.send('eth_getTransactionReceipt', [row.hash]);
        if (got) {
            assert.equal(got.blockHash, row.block);
            assert.equal(fmt(got.gasUsed), row.gasUsed);
            assert.equal(Number(got.status), row.status);
            assert.deepEqual(got.logs, row.logs);
            return;
        }
        await new Promise(done => setTimeout(done, 150));
    }
    throw new Error('paired observer did not recover signed receipt ' + row.hash);
}

async function runContinuation(wallets, roles, token, managerAddress, appSend) {
    const manager = new Contract(managerAddress, app.abi, provider);
    assert.equal(await manager.nextJobId(), BigInt(continuation.starting_next_job_id));
    assert.equal(await manager.nextTokenId(), BigInt(continuation.starting_next_completion_token));
    const jobs = continuation.jobs;
    const out = [];
    if (observerClient) for (const row of inventory) await doubleReceipt(row);
    const perform = async (role, method, params, status = 1) => {
        const receipt = await appSend(role, method, params, status);
        const signed = inventory.at(-1);
        assert.equal(signed.hash, receipt.transactionHash);
        const state = await aState(provider, roles, token, managerAddress, signed.block);
        await doubleReceipt(signed);
        if (observerClient) assert.deepEqual(await aState(observerClient, roles, token, managerAddress, signed.block), state);
        out.push({role, method, params, status, signed, state});
        console.log('retained', out.length, signed.number, role, method);
    };
    for (const job of jobs) await perform('employer', 'createJob', [job.spec, job.payout_micro_units, continuation.assignment_timeout_seconds, 'Scoped multi-Job qualification']);
    for (const job of jobs) await perform('agent', 'applyForJob', [job.id, '', []]);
    for (const job of jobs) {
        const core = await manager.getJobCore(job.id);
        assert.equal(core.assignedAgent.toLowerCase(), roles.agent.toLowerCase());
        assert.equal(core.completed, false);
    }
    const peakEscrow = await manager.lockedEscrow();
    assert.equal(peakEscrow, jobs.reduce((total, {payout_micro_units}) => total + BigInt(payout_micro_units), 0n));
    const peakAgentBonds = await manager.lockedAgentBonds();
    assert(peakAgentBonds > 0);
    for (const job of jobs) await perform('agent', 'requestJobCompletion', [job.id, job.delivery]);
    for (const role of continuation.reviewers) for (const job of jobs) await perform(role, 'validateJob', [job.id, '', []]);
    const peakReviewerBonds = await manager.lockedValidatorBonds();
    assert(peakReviewerBonds > 0);
    const id = jobs[0].id;
    await perform('reviewer1', 'finalizeJob', [id], 0);
    await perform('agent', 'acceptJob', [id], 0);
    for (const job of jobs) await perform('employer', 'acceptJob', [job.id]);
    await perform('employer', 'acceptJob', [id], 0);
    for (let i = 0; i < jobs.length; i++) {
        const nft = continuation.starting_next_completion_token + i;
        const owner = await manager.ownerOf(nft);
        assert.equal(owner.toLowerCase(), roles.employer.toLowerCase());
        assert.equal(await manager.tokenURI(nft), jobs[i].delivery);
        assert.equal((await manager.getJobCore(jobs[i].id)).completed, true);
    }
    const final = out.at(-1);
    assert(final && Object.values(final.state.liabilities).every(value => value === '0'));
    assert.equal(final.state.balances.manager, '0');
    assert.equal(final.state.supply, '840000000');
    assert.equal(await manager.nextJobId(), BigInt(continuation.starting_next_job_id + jobs.length));
    assert.equal(await manager.nextTokenId(), BigInt(continuation.starting_next_completion_token + jobs.length));
    assert.equal(await manager.challengePeriodAfterApproval(), BigInt(work.post_approval_challenge_seconds));
    assert.equal(await manager.completionReviewPeriod(), BigInt(work.completion_review_seconds));
    const block = await rpc('eth_getBlockByHash', [final.signed.block, false]);
    if (observerClient) {
        const peerBlock = await observerClient.send('eth_getBlockByHash', [final.signed.block, false]);
        assert.equal(peerBlock.stateRoot, block.stateRoot);
    }
    return {overlapping_assigned_jobs: jobs.length, completed_jobs: jobs.length, receipt_count: out.length,
        peer_confirmation: observerClient !== undefined, refusals: out.filter(row => !row.status).length,
        max_open_escrow: fmt(peakEscrow), max_agent_bonds: fmt(peakAgentBonds), max_reviewer_bonds: fmt(peakReviewerBonds),
        terminal_block: {hash: block.hash, height: fmt(block.number), state_root: block.stateRoot}, terminal: final.state, rows: out};
}

try {
    const result = await execute();
    await writeFile(output, JSON.stringify(result, null, 2) + '\n', {flag: 'wx'});
    console.log(result.status, result.application_terminal_block.hash);
} catch (error) {
    await writeFile(output + '.partial.json', JSON.stringify(inventory, null, 2) + '\n', {flag: 'wx'});
    throw error;
} finally {
    provider.destroy();
    observerClient?.destroy();
}
