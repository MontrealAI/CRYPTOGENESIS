/** Check the retained Geth workload against its frozen economics from an imported chain. */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { resolve } from 'node:path';

const [ethersRoot, endpoint, buildPath, coordinatesPath, terminalHash] = process.argv.slice(2);
const url = new URL(endpoint);
assert(url.protocol === 'http:' && url.hostname === '127.0.0.1', 'the verifier requires a local reader');
assert.match(terminalHash, /^0x[0-9a-f]{64}$/, 'supply the trusted terminal block hash');
const require = createRequire(import.meta.url);
const { Interface, JsonRpcProvider, ZeroAddress, toQuantity } = require(resolve(ethersRoot));
const bytes = await readFile(buildPath);
const manifest = JSON.parse(await readFile(new URL('./evidence/build.json', import.meta.url)));
assert.equal(createHash('sha256').update(bytes).digest('hex'), manifest.output_sha256, 'compiler artifact identity');
const build = JSON.parse(bytes);
const managerABI = new Interface(build.contracts['contracts/AGIJobManager.sol'].AGIJobManager.abi);
const tokenABI = new Interface(build.contracts['contracts/test/MockERC20.sol'].MockERC20.abi);
const {workload} = JSON.parse(await readFile(new URL('./freeze.json', import.meta.url)));
const coordinates = JSON.parse(await readFile(coordinatesPath));
const lower = address => {
    assert.match(address, /^0x[0-9a-f]{40}$/i, 'invalid role or contract address');
    return address.toLowerCase();
};
const roleNames = ['governor', 'employer', 'agent', 'reviewer1', 'reviewer2', 'reviewer3', 'recipient30', 'recipient10'];
const roles = Object.fromEntries(roleNames.map(role => [role, lower(coordinates.roles[role])]));
const token = lower(coordinates.token);
const manager = lower(coordinates.manager);
const party = {...roles, manager, mint: ZeroAddress};
assert.equal(new Set(Object.values(party).concat(token)).size, 11, 'duplicate or zero economic identity');

const provider = new JsonRpcProvider(endpoint, undefined, {batchMaxCount: 1});
const rpc = (method, params = []) => provider.send(method, params);
const feesByDebit = new Map();
const ethDeltas = new Map();
const tokenDeltas = new Map(Object.values(party).map(account => [account, 0n]));
const movements = [];
const liabilityMethods = ['lockedEscrow', 'lockedAgentBonds', 'lockedValidatorBonds', 'lockedDisputeBonds', 'lockedClaims'];
const custody = {lockedEscrow: 0n, lockedAgentBonds: 0n, lockedValidatorBonds: 0n, lockedDisputeBonds: 0n, lockedClaims: 0n};
const balances = Object.entries(workload.initial_micro_units);
const accepted = workload.accepted_job;
const refund = workload.refund_job;
const payout = BigInt(accepted.payout_micro_units);
const duration = BigInt(workload.assignment_timeout_seconds);
const refundAmount = BigInt(refund.payout_micro_units);
const reviewRoles = ['reviewer1', 'reviewer2', 'reviewer3'];
let burn = 0n, tips = 0n, supply = 0n;
const decimal = value => value.toString();
const transport = (abi, target, name, args, height) => rpc('eth_call', [
    {to: target, data: abi.encodeFunctionData(name, args)}, toQuantity(height),
]).then(value => abi.decodeFunctionResult(name, value));
const viewManager = (name, args, height) => transport(managerABI, manager, name, args, height);
const viewToken = (name, args, height) => transport(tokenABI, token, name, args, height);
const add = (map, address, delta) => map.set(address, (map.get(address) ?? 0n) + delta);
const step = (actor, method, args, {kind = 'manager', transfers = [], reserved = {}, status = 1} = {}) =>
    ({actor, method, args, kind, transfers, reserved, status});

async function decodeBlocks(last) {
    const blocks = [];
    for (let height = 1; height <= last; height++) {
        const block = await rpc('eth_getBlockByNumber', [toQuantity(height), true]);
        assert.equal(BigInt(block.number), BigInt(height));
        assert.equal(block.transactions.length, 1, 'fixture requires one signed transaction per block');
        const tx = block.transactions[0];
        const receipt = await rpc('eth_getTransactionReceipt', [tx.hash]);
        assert.equal(receipt.blockHash, block.hash);
        assert.equal(receipt.transactionHash, tx.hash);
        assert(['0x0', '0x2'].includes(tx.type), 'unregistered fee type');
        if (tx.chainId) assert.equal(BigInt(tx.chainId), 1337n);
        assert.equal(BigInt(block.gasUsed), BigInt(receipt.gasUsed), 'receipt gas total differs from the block');
        const from = lower(tx.from), miner = lower(block.miner);
        const value = BigInt(tx.value), gas = BigInt(receipt.gasUsed);
        const fee = gas * BigInt(receipt.effectiveGasPrice);
        const destroyed = gas * BigInt(block.baseFeePerGas);
        assert(destroyed <= fee);
        assert(Number(receipt.status) === 1 || value === 0n, 'fixture forbids value on a reverted transaction');
        add(ethDeltas, from, -fee - value);
        add(feesByDebit, from, fee);
        add(ethDeltas, miner, fee - destroyed);
        if (value) add(ethDeltas, lower(tx.to), value);
        burn += destroyed;
        tips += fee - destroyed;
        blocks.push({block, tx, receipt});
    }
    assert.equal(blocks.at(-1).block.hash, terminalHash, 'history moved while being checked');
    return blocks;
}

function expectedSteps(agentBond, validatorBond) {
    return [
        ...balances.map(([role, amount]) => step('governor', 'mint', [roles[role], amount], {
            kind: 'token', transfers: [['mint', role, BigInt(amount)]],
        })),
        ...balances.map(([role, amount]) => step(role, 'approve', [manager, amount], {kind: 'token'})),
        step('governor', 'addAdditionalAgent', [roles.agent]),
        ...reviewRoles.map(role => step('governor', 'addAdditionalValidator', [roles[role]])),
        step('governor', 'unpauseIntake', []),
        step('employer', 'createJob', [accepted.spec, payout, duration, accepted.details], {
            transfers: [['employer', 'manager', payout]], reserved: {lockedEscrow: payout},
        }),
        step('agent', 'applyForJob', [0, '', []], {
            transfers: [['agent', 'manager', agentBond]], reserved: {lockedAgentBonds: agentBond},
        }),
        step('agent', 'requestJobCompletion', [0, accepted.delivery]),
        ...reviewRoles.map(role => step(role, 'validateJob', [0, '', []], {
            transfers: [[role, 'manager', validatorBond]], reserved: {lockedValidatorBonds: validatorBond},
        })),
        step('reviewer1', 'finalizeJob', [0], {status: 0}),
        step('agent', 'acceptJob', [0], {status: 0}),
        step('employer', 'acceptJob', [0], {
            transfers: [
                ...reviewRoles.map(role => ['manager', role, validatorBond + BigInt(accepted.terminal_delta_micro_units[role])]),
                ...['recipient30', 'recipient10', 'agent'].map(role => [
                    'manager', role, BigInt(accepted.terminal_delta_micro_units[role]),
                ]),
                ['manager', 'agent', agentBond],
            ],
            reserved: {lockedEscrow: -payout, lockedAgentBonds: -agentBond, lockedValidatorBonds: -3n * validatorBond},
        }),
        step('employer', 'acceptJob', [0], {status: 0}),
        step('employer', 'createJob', [refund.spec, refundAmount, duration, refund.details], {
            transfers: [['employer', 'manager', refundAmount]], reserved: {lockedEscrow: refundAmount},
        }),
        step('employer', 'cancelJob', [1], {
            transfers: [['manager', 'employer', refundAmount]], reserved: {lockedEscrow: -refundAmount},
        }),
        step('employer', 'cancelJob', [1], {status: 0}),
    ];
}

async function checkAt(records, expected) {
    assert.equal(records.length, expected.length, 'post-deployment transaction roster differs');
    const transferTopic = tokenABI.getEvent('Transfer').topicHash;
    for (let i = 0; i < records.length; i++) {
        const {block, tx, receipt} = records[i];
        const want = expected[i], height = Number(block.number);
        const abi = want.kind === 'token' ? tokenABI : managerABI;
        const context = String(height) + ' ' + want.actor + ' ' + want.method;
        assert.equal(lower(tx.from), roles[want.actor], context);
        assert.equal(lower(tx.to), want.kind === 'token' ? token : manager, context);
        assert.equal(BigInt(tx.value), 0n, context);
        assert.equal(tx.input, abi.encodeFunctionData(want.method, want.args), context);
        assert.equal(Number(receipt.status), want.status, context);
        if (!want.status) assert.equal(receipt.logs.length, 0, 'refused transaction emitted logs');
        const transfers = receipt.logs.filter(log => lower(log.address) === token && log.topics[0] === transferTopic)
            .map(log => tokenABI.decodeEventLog('Transfer', log.data, log.topics));
        const actual = transfers.map(row => [lower(row.from), lower(row.to), row.value]);
        const required = want.transfers.map(([from, to, amount]) => [party[from], party[to], amount]);
        assert.deepEqual(actual, required, context + ' token transfers');
        for (const [from, to, amount] of actual) {
            if (from === ZeroAddress) supply += amount;
            else add(tokenDeltas, from, -amount);
            add(tokenDeltas, to, amount);
        }
        for (const [name, delta] of Object.entries(want.reserved)) custody[name] += delta;
        const [total] = await viewToken('totalSupply', [], height);
        assert.equal(total, supply, context + ' supply');
        for (const [account, expectedBalance] of tokenDeltas) {
            if (account === ZeroAddress) continue;
            const [balance] = await viewToken('balanceOf', [account], height);
            assert.equal(balance, expectedBalance, context + ' balance');
        }
        for (const name of liabilityMethods) {
            assert.equal((await viewManager(name, [], height))[0], custody[name], context + ' ' + name);
        }
        movements.push({height, transaction: tx.hash, role: want.actor, call: want.method,
                        status: want.status, transfers: want.transfers.map(([from, to, amount]) => [from, to, decimal(amount)]),
                        custody: Object.fromEntries(Object.entries(custody).map(([name, amount]) => [name, decimal(amount)]))});
    }
}

try {
    assert.equal(BigInt(await rpc('eth_chainId')), 1337n, 'refuse any non-fixture Ethereum network');
    const latest = await rpc('eth_getBlockByNumber', ['latest', false]);
    assert.equal(latest.hash, terminalHash, 'wrong retained terminal block');
    assert.equal(BigInt(latest.number), 46n, 'wrong original fixture height');
    const blocks = await decodeBlocks(46);
    const tokenDeployment = blocks.find(row => row.receipt.contractAddress && lower(row.receipt.contractAddress) === token);
    const deployment = blocks.find(row => row.receipt.contractAddress && lower(row.receipt.contractAddress) === manager);
    const initial = Number(deployment?.block.number);
    assert(tokenDeployment && initial === 18 && Number(tokenDeployment.block.number) === 9);
    assert.equal(lower(deployment.tx.from), roles.governor);
    for (const [method, address] of [['owner', roles.governor], ['usdcToken', token],
                                     ['wallet30', roles.recipient30], ['wallet10', roles.recipient10]]) {
        assert.equal(lower((await viewManager(method, [], initial))[0]), address, method);
    }
    assert.equal((await viewToken('decimals', [], initial))[0], BigInt(workload.test_token_decimals));
    for (const [method, expected] of [['completionReviewPeriod', workload.completion_review_seconds],
                                      ['challengePeriodAfterApproval', workload.post_approval_challenge_seconds]]) {
        assert.equal((await viewManager(method, [], initial))[0], BigInt(expected), method);
        assert.equal((await viewManager(method, [], 46))[0], BigInt(expected), method);
    }
    // Released default formulas use an exact integer duration premium and clamp positive collateral.
    const agentFloor = payout * 500n / 10_000n;
    const agentBond = agentFloor + agentFloor * duration / 10_000_000n;
    const validatorBond = payout * 1500n / 10_000n;
    assert(agentFloor >= 1_000_000n && agentBond <= payout && validatorBond >= 10_000_000n && validatorBond <= payout);
    await checkAt(blocks.slice(initial), expectedSteps(agentBond, validatorBond));
    assert.equal(lower((await viewManager('ownerOf', [0], 46))[0]), roles.employer, 'completion NFT ownership');
    assert.equal((await viewManager('nextTokenId', [], 46))[0], 1n, 'multiple completion NFTs');
    const deadlines = await viewManager('getJobDeadlines', [0], 39);
    assert.equal(deadlines.assignmentDeadline - BigInt(blocks[34].block.timestamp), duration);
    assert.equal(deadlines.reviewEnd - BigInt(blocks[35].block.timestamp), BigInt(workload.completion_review_seconds));
    assert(BigInt(blocks[39].block.timestamp) <= deadlines.settlementAfter, 'automatic finalization was not premature');
    assert(Object.values(custody).every(value => value === 0n));
    for (const [role, delta] of Object.entries(accepted.terminal_delta_micro_units)) {
        assert.equal(tokenDeltas.get(roles[role]) - BigInt(workload.initial_micro_units[role] ?? 0), BigInt(delta));
    }
    for (const [address, delta] of ethDeltas) {
        const initialWei = BigInt(await rpc('eth_getBalance', [address, '0x0']));
        const terminalWei = BigInt(await rpc('eth_getBalance', [address, '0x2e']));
        assert.equal(terminalWei - initialWei, delta, 'fee or prefund discrepancy ' + address);
    }
    const feeTotal = [...feesByDebit.values()].reduce((sum, fee) => sum + fee, 0n);
    assert.equal(feeTotal, burn + tips, 'unreconciled execution fees');
    console.log(JSON.stringify({
        schema: 'sovereign.geth-economic-history-readback/v1', terminal_block: terminalHash, blocks: blocks.length,
        signed_postdeploy_transactions: movements.length, refused_controls: movements.filter(row => !row.status).length,
        terminal_token_supply_micro_units: decimal(supply), terminal_liabilities_micro_units: '0',
        completion_nft_owner: roles.employer, total_fees_wei: decimal(feeTotal), burned_wei: decimal(burn),
        proposer_tips_wei: decimal(tips), wei_balances_reconciled: ethDeltas.size,
        movements, scope: 'Valueless Geth Prague, freshly restored signed history under common administration.',
    }, null, 2));
} finally {
    provider.destroy();
}
