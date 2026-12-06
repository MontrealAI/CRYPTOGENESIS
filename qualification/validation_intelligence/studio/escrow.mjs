const decimal = /^(?:0|[1-9][0-9]{0,77})$/;
const identifier = /^[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}$/;
const isDecimal = value => typeof value === 'string' && decimal.test(value);

export function reconcile(claim, evidence) {
  if (!isDecimal(claim.funded) || BigInt(claim.funded) === 0n || !['open', 'closed'].includes(claim.phase)) {
    return {status: 'ABSTAIN', reason: 'INVALID_CONTRACT'};
  }
  if (!isDecimal(evidence.outstanding) || !Array.isArray(evidence.effects) || evidence.effects.length > 256) {
    return {status: 'FAIL', reason: 'MALFORMED_EVIDENCE'};
  }
  const seen = new Set();
  const totals = {payment: 0n, refund: 0n};
  let duplicate = false;
  for (const effect of evidence.effects) {
    if (typeof effect.id !== 'string' || !identifier.test(effect.id) || !['payment', 'refund'].includes(effect.kind) ||
        !isDecimal(effect.amount) || BigInt(effect.amount) === 0n) {
      return {status: 'FAIL', reason: 'MALFORMED_EVIDENCE'};
    }
    if (seen.has(effect.id)) {
      duplicate = true;
      continue;
    }
    seen.add(effect.id);
    totals[effect.kind] += BigInt(effect.amount);
  }
  if (duplicate) return {status: 'FAIL', reason: 'DUPLICATE_EFFECT'};
  const accounted = totals.payment + totals.refund + BigInt(evidence.outstanding);
  const report = {accounted: accounted.toString(), payment: totals.payment.toString(), refund: totals.refund.toString()};
  if (accounted !== BigInt(claim.funded)) return {...report, status: 'FAIL', reason: 'ESCROW_MISMATCH'};
  if ((evidence.outstanding === '0') !== (claim.phase === 'closed')) {
    return {...report, status: 'FAIL', reason: 'PHASE_MISMATCH'};
  }
  return {...report, status: 'PASS', reason: 'ESCROW_RECONCILED'};
}

export async function sha256Hex(bytes) {
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(hash), byte => byte.toString(16).padStart(2, '0')).join('');
}

export async function escrowMission(claim, evidence) {
  const identity = await sha256Hex(new TextEncoder().encode(JSON.stringify([claim, evidence])));
  return {version: 1, id: `studio-${identity}`, purpose: 'Check the declared escrow ledger.', claim};
}
