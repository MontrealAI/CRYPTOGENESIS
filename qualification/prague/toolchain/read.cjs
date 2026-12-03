const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { Interface, JsonRpcProvider } = require("./node_modules/ethers");

async function main() {
  const input = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const url = process.argv[3];
  const artifact = JSON.parse(fs.readFileSync(path.join(__dirname, "../universal-tape-solidity.json"), "utf8"));
  const abi = new Interface(artifact.artifacts.UniversalTape.abi);
  const provider = new JsonRpcProvider(url, undefined, { batchMaxCount: 1 });
  try {
    assert.equal(await provider.getBlockNumber(), input.height);
    assert.notEqual(await provider.getCode(input.to), "0x");
    assert.ok((await provider.getBalance(input.from)) > 0n);
    assert.equal(await provider.getStorage(input.to, 66), "0x" + "00".repeat(32));
    const calldata = abi.encodeFunctionData("inspect", [2, 0]);
    const result = await provider.call({ from: input.from, to: input.to, data: calldata });
    assert.equal(abi.decodeFunctionResult("inspect", result)[0], BigInt(input.steps));
    const response = await fetch(url, { method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ id: 1, jsonrpc: "2.0", method: "eth_sendRawTransaction", params: ["0x"] }) });
    assert.equal((await response.json()).error.code, -32601);
    process.stdout.write(JSON.stringify({ ethers: "6.15.0", steps: input.steps,
      native_authority_preserved: true, verified_methods: ["eth_blockNumber", "eth_getCode", "eth_getBalance",
      "eth_getStorageAt", "eth_call", "eth_chainId"], head_height: input.height }) + "\n");
  } finally {
    provider.destroy();
  }
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
