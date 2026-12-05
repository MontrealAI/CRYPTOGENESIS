const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { Interface, JsonRpcProvider } = require("./node_modules/ethers");

async function main() {
  const input = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const url = process.argv[3];
  const artifact = JSON.parse(fs.readFileSync(path.join(__dirname, "../universal-tape-solidity.json"), "utf8"));
  const abi = new Interface(artifact.artifacts.UniversalTape.abi);
  const provider = new JsonRpcProvider(url);
  const expectedMethods = ["eth_blockNumber", "eth_getCode", "eth_getBalance", "eth_getStorageAt", "eth_call"];
  const batchedMethods = new Set();
  try {
    await provider.on("debug", event => {
      if (event.action === "sendRpcPayload" && Array.isArray(event.payload)) {
        for (const request of event.payload) batchedMethods.add(request.method);
      }
    });
    await provider.getNetwork();
    const calldata = abi.encodeFunctionData("inspect", [2, 0]);
    const [height, code, balance, storage, result] = await Promise.all([
      provider.getBlockNumber(), provider.getCode(input.to), provider.getBalance(input.from),
      provider.getStorage(input.to, 66), provider.call({ from: input.from, to: input.to, data: calldata }),
    ]);
    assert.equal(height, input.height);
    assert.notEqual(code, "0x");
    assert.ok(balance > 0n);
    assert.equal(storage, "0x" + "00".repeat(32));
    assert.equal(abi.decodeFunctionResult("inspect", result)[0], BigInt(input.steps));
    assert.ok(expectedMethods.every(method => batchedMethods.has(method)), "Expected concurrent ethers batched reads");
    const response = await fetch(url, { method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify([
        { id: "write", jsonrpc: "2.0", method: "eth_sendRawTransaction", params: ["0x"] },
        { id: "read", jsonrpc: "2.0", method: "eth_blockNumber" },
      ]) });
    const [refusal, read] = await response.json();
    assert.equal(refusal.id, "write");
    assert.equal(refusal.error.code, -32601);
    assert.equal(read.id, "read");
    assert.equal(BigInt(read.result), BigInt(input.height));
    process.stdout.write(JSON.stringify({ ethers: "6.15.0", steps: input.steps,
      native_authority_preserved: true, verified_methods: [...expectedMethods, "eth_chainId"],
      batched_methods: expectedMethods, head_height: input.height }) + "\n");
  } finally {
    provider.destroy();
  }
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
