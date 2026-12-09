import { verifyWitness } from "./checkpoint.mjs";
import { canonical, check, commitmentPattern, digest, encode, fields, matches, object, shaHex } from "./wire.mjs";

export const transactionPattern = /^[0-9a-f]{64}$/;

export function verifySettlement(network, packet, expectedId, now, previous) {
  fields(packet, ["schema", "checkpoint", "blocks", "id"]);
  const { blocks } = packet;
  check(packet.schema === "cryptogenesis.wallet.browser-settlement.v1" &&
    matches(expectedId, transactionPattern) && packet.id === expectedId &&
    Array.isArray(blocks) && blocks.length >= 1 && blocks.length <= 12, "proof");
  const statement = verifyWitness(network, packet.checkpoint, now, previous);
  let blockId = statement.block_id;
  let height = statement.height;
  for (const body of blocks) {
    object(body);
    check(height >= 1n && body.chain_id === network.chain && body.height === height &&
      matches(body.parent_hash, commitmentPattern) && Array.isArray(body.transactions) &&
      digest("block", body) === blockId, "proof");
    if (height === statement.height) check(body.state_root === statement.state_root, "proof");
    if (height === 1n && network.firstBlock) check(blockId === network.firstBlock, "proof");
    blockId = body.parent_hash;
    height -= 1n;
  }
  const included = blocks.at(-1);
  check(included.transactions.some((item) => shaHex(encode(canonical(item))) === expectedId), "proof");
  return { id: expectedId, height: included.height, block: digest("block", included), statement };
}
