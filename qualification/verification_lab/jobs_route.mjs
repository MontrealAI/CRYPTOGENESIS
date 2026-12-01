// Run the pinned AGI Jobs v0 receiver with a local evidence checker.
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { canonical, payloadDigest } from './discovery-lab-contract.mjs';
import { receiveDiscoveryLabWorkRequest } from './discovery-lab-work-request.mjs';

const context = JSON.parse(readFileSync('route-context.json', 'utf8'));
const docket = readFileSync('job-docket.json');
const preflight = readFileSync('preflight.json');
const sha256 = bytes => createHash('sha256').update(bytes).digest('hex');
const requestFor = async (payload, commission = context.commission) => canonical({
  schema: 'successor-discovery-work-request/v1',
  ...context.bindings,
  stage: 'execute',
  inputArtifacts: [context.docketSha],
  resourceLimits: { acquisitions: 4, search: 0, checking: 40000, memoryBytes: 8000000,
    storageBytes: 4000000, workerCapacity: 1, installations: 0, elapsedMs: 12000 },
  executionMode: 'synthetic-local',
  commission,
  payload,
  payloadDigest: await payloadDigest(payload),
});

let checks = 0;
const options = {
  expectedBindings: context.bindings,
  expectedCommission: context.expectedCommission,
  inspectCampaign(payload, { request }) {
    checks++;
    const started = performance.now();
    const packetBound = canonical(payload) === canonical(context.payload)
      && request.inputArtifacts.length === 1 && request.inputArtifacts[0] === context.docketSha
      && sha256(docket) === context.docketSha;
    const captured = packetBound && sha256(preflight) === context.preflightSha ? JSON.parse(preflight) : null;
    const result = captured?.docket_sha256 === context.docketSha ? captured.result : null;
    const accepted = result?.qualification === 'verified-local'
      && result.job_sha256 === context.pins.job_sha && result.authority === 'none';
    return {
      accepted,
      resourceUsed: { acquisitions: packetBound ? 3 : 0, search: 0, checking: 10000,
        memoryBytes: docket.length + preflight.length, storageBytes: 0, workerCapacity: packetBound ? 1 : 0,
        installations: 0, elapsedMs: Math.ceil(performance.now() - started + (packetBound ? context.replayMs : 0)) },
      reasons: accepted ? [] : [packetBound ? 'DETACHED_DOCKET_REJECTED' : 'EVIDENCE_REFERENCE_MISMATCH'],
    };
  },
};

const correct = await requestFor(context.payload);
const qualified = await receiveDiscoveryLabWorkRequest(correct, options);
const wrong = await requestFor({ ...context.payload, docket_sha256: '0'.repeat(64) });
const substituted = await receiveDiscoveryLabWorkRequest(wrong, options);
let nonzero;
try {
  await receiveDiscoveryLabWorkRequest(await requestFor(context.payload,
    { ...context.commission, capBaseUnits: '1' }), options);
} catch (error) {
  nonzero = { rejected: true, authority: error.authority };
}
if (qualified.state !== 'local-checked' || substituted.state !== 'local-rejected'
    || !nonzero?.rejected || checks !== 2 || qualified.authority !== 'none'
    || qualified.lifecycle.reservedBaseUnits !== '0') {
  throw Error('Local zero-value route did not satisfy the rehearsal');
}
process.stdout.write(JSON.stringify({ qualified, substituted, nonzero, checkerCalls: checks }) + '\n');
