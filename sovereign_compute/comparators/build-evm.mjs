import {readFile, writeFile} from "node:fs/promises";
import {createRequire} from "node:module";
import {resolve} from "node:path";

const require = createRequire(import.meta.url);
const solc = require(resolve(process.argv[2]));
if (solc.version() !== "0.8.37+commit.f401782d.Emscripten.clang") {
  throw Error("Use the exact qualified comparison compiler");
}
const content = await readFile(new URL("./MultiAsset.sol", import.meta.url), "utf8");
const source = {language:"Solidity",sources:{"MultiAsset.sol":{content}},
  settings:{optimizer:{enabled:true,runs:200},evmVersion:"cancun",metadata:{bytecodeHash:"none"},
    outputSelection:{"*":{"*":["evm.deployedBytecode.object"]}}}};
const result = JSON.parse(solc.compile(JSON.stringify(source)));
if (result.errors?.some(error => error.severity === "error")) throw Error(JSON.stringify(result.errors));
await writeFile(process.argv[3], result.contracts["MultiAsset.sol"].MultiAsset.evm.deployedBytecode.object + "\n", {
  flag:"wx",mode:0o644
});
