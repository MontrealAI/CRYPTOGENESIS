// A minimal Snap handler candidate with no signing, entropy or network permissions.
const ID = /^[0-9a-f]{96}:[0-9a-f]{96}$/;
const AMOUNT = /^(0|[1-9][0-9]{0,18})$/;
const ACCOUNT = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/;
const OPERATIONS = new Set(["transfer", "sponsor_account", "set_recovery", "clear_recovery", "rotate", "recover"]);
function isAmount(value) {
  return typeof value === "string" && AMOUNT.test(value) && BigInt(value) <= 9223372036854775807n;
}

export async function onRpcRequest({request}) {
  if (request.method === "sovereign_describe") {
    return {schema:"cryptogenesis.snap-preview.v1", capability:"unverified-request-preview"};
  }
  if (request.method !== "sovereign_preview") throw new Error("SOVEREIGN preview method not available");
  const record = request.params;
  if (!record || typeof record !== "object" || Array.isArray(record) ||
      Object.keys(record).sort().join(",") !== "actor,amount,approval,fee,operation,recipient,tip" ||
      !OPERATIONS.has(record.operation) ||
      typeof record.actor !== "string" || !ACCOUNT.test(record.actor) ||
      !(record.recipient === null || (typeof record.recipient === "string" && ACCOUNT.test(record.recipient))) ||
      !(record.amount === null || isAmount(record.amount)) ||
      !isAmount(record.fee) ||
      typeof record.tip !== "string" || !ID.test(record.tip) ||
      typeof record.approval !== "string" || !ID.test(record.approval)) {
    throw new Error("Supply the bounded native wallet preview");
  }
  return {schema:"cryptogenesis.snap-preview.v1", verified:false, ...record};
}
