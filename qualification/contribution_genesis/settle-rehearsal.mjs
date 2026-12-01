// Exercise the contribution's digests with the published Manager on a disposable EVM.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [managerRoot, contextPath] = process.argv.slice(2);
assert.equal(process.argv.length, 4, 'provide the compiled Manager checkout and local fixture context');
const root = path.resolve(managerRoot);
const revision = execFileSync('git', ['-C', root, 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
assert.equal(revision, 'd6acab622698e44254f78a5e0b7e1023c223457e');
assert.equal(execFileSync('git', ['-C', root, 'diff', 'HEAD', '--'], { encoding: 'utf8' }), '');
const context = JSON.parse(readFileSync(contextPath, 'utf8'));
assert.equal(context.mode, 'local-signature-fixture');
assert.equal(context.verified_review.signature, 'verified');
assert.equal(context.verified_review.administrative_independence, 'requires-separate-enrollment-evidence');
const hash = name => createHash('sha256').update(readFileSync(path.resolve(path.dirname(contextPath), name))).digest('hex');
const commission = hash('commission.json');
const review = hash('signed-rehearsal-review.json');
assert.equal(context.expected_commission_sha256, commission);
assert.equal(context.verified_review.review_sha256, review);
const specURI = 'sha256:' + commission;
const reviewURI = 'sha256:' + review;

const configPath = path.join(root, 'hardhat.config.mjs');
const { default: base } = await import(pathToFileURL(configPath));
const { createHardhatRuntimeEnvironment } = await import(pathToFileURL(
  path.join(root, 'node_modules/hardhat/dist/src/hre.js')));
const local = base.networks.hardhat;
assert.equal(local.type, 'edr-simulated');
assert.equal(local.chainId, 31337);
assert.equal(local.forking, undefined);
const hre = await createHardhatRuntimeEnvironment({ ...base, networks: { hardhat: local } }, { config: configPath }, root);
const chain = await hre.network.connect('hardhat');

try {
  const E = chain.ethers;
  const send = async action => (await action).wait();
  const rpc = (method, params = []) => chain.provider.request({ method, params });
  const [owner, buyer, worker, reviewer1, reviewer2, wallet30, wallet10] = await E.getSigners();
  const pools = {};
  async function deploy(name, args = []) {
    const artifact = await hre.artifacts.readArtifact(name);
    const libraries = {};
    for (const [source, names] of Object.entries(artifact.linkReferences || {})) {
      for (const library of Object.keys(names)) libraries[source + ':' + library] = pools[library];
    }
    const instance = await (await E.getContractFactory(name, { libraries })).deploy(...args);
    await instance.waitForDeployment();
    return instance;
  }
  for (const name of ['UriUtils', 'TransferUtils', 'BondMath', 'ReputationMath', 'ENSOwnership',
    'NftEligibility', 'JobSettlement', 'JobValidation']) pools[name] = (await deploy(name)).target;
  const token = await deploy('MockUSDCControls');
  const ens = await deploy('MockENSRegistry');
  const wrapper = await deploy('MockNameWrapper');
  const names = ['club.agi.eth', 'agent.agi.eth', 'alpha.club.agi.eth', 'alpha.agent.agi.eth'].map(E.namehash);
  const manager = await deploy('AGIJobManager', [token.target, 'ipfs://', [ens.target, wrapper.target], names,
    [E.ZeroHash, E.ZeroHash], [wallet30.address, wallet10.address], owner.address]);
  assert.equal((await E.provider.getNetwork()).chainId, 31337n);
  await send(manager.unpauseIntake());
  await send(manager.setRequiredValidatorApprovals(2));
  await send(manager.setVoteQuorum(2));

  for (const [account, name] of [[worker, 'worker.alpha.agent.agi.eth'],
    [reviewer1, 'fixtureone.club.agi.eth'], [reviewer2, 'fixturetwo.club.agi.eth']]) {
    const node = E.namehash(name);
    await send(ens.setOwner(node, wrapper.target));
    await send(wrapper.setOwner(BigInt(node), account.address));
  }
  const accounts = [buyer, worker, reviewer1, reviewer2, wallet30, wallet10];
  for (const account of accounts) {
    await send(token.mint(account.address, E.parseUnits('1000000', 6)));
    await send(token.connect(account).approve(manager.target, E.MaxUint256));
  }
  const balances = () => Promise.all(accounts.map(account => token.balanceOf(account.address)));
  const before = await balances();
  const mockNominal = E.parseUnits('100', 6);
  await assert.rejects(manager.connect(buyer).createJob.staticCall(specURI, 0n, 3600, 'Zero budget probe'));
  await send(manager.connect(buyer).createJob(specURI, mockNominal, 3600, 'Local valueless contribution rehearsal'));
  await send(manager.connect(worker).applyForJob(0, 'worker', []));
  await send(manager.connect(worker).requestJobCompletion(0, reviewURI));
  assert.equal(await manager.getJobSpecURI(0), specURI);
  assert.equal(await manager.getJobCompletionURI(0), reviewURI);
  assert.equal(await manager.lockedEscrow(), mockNominal);
  await assert.rejects(manager.finalizeJob.staticCall(0));
  await send(manager.connect(reviewer1).validateJob(0, 'fixtureone', []));
  await send(manager.connect(reviewer2).validateJob(0, 'fixturetwo', []));
  const deadlines = await manager.getJobDeadlines(0);
  await rpc('evm_setNextBlockTimestamp', [Number(deadlines.settlementAfter) + 1]);
  const settled = await send(manager.finalizeJob(0));
  assert.equal((await manager.getJobCore(0)).completed, true);
  const after = await balances();
  const sum = values => values.reduce((a, b) => a + b, 0n);
  assert.equal(sum(after), sum(before));
  assert.equal(await token.balanceOf(manager.target), 0n);
  for (const name of ['lockedEscrow', 'lockedAgentBonds', 'lockedValidatorBonds', 'lockedDisputeBonds', 'lockedClaims']) {
    assert.equal(await manager[name](), 0n);
  }
  console.log(JSON.stringify({ schema: 'sovereign.contribution-settlement-rehearsal.v1', job: 'sovereign-contribution-0001',
    manager_revision: revision, commission_sha256: commission, rehearsal_review_sha256: review,
    network: { type: 'edr-simulated', chain_id: 31337, fork: false, broadcast_transactions: 0 },
    real_base_units: '0', mock_base_units: mockNominal.toString(), transaction: settled.hash,
    checks: ['zero-payout-intake-rejected', 'exact-digests-read-back', 'premature-finalization-rejected',
      'approved-after-review-window', 'no-locked-funds-remain', 'mock-balance-conservation'],
    reviewer_administration: 'local-fixture', contribution_acceptance: 'pending-external-review' }, null, 2));
} finally {
  await chain.close();
}
