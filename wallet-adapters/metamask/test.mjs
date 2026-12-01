import { strict as assert } from "node:assert";
import { readFile } from "node:fs/promises";
import { runInNewContext } from "node:vm";
import { checksum, stableJson } from "./build.mjs";

const base = new URL(".", import.meta.url);
const bundle = await readFile(new URL("dist/bundle.js", base), "utf8");
const manifest = JSON.parse(await readFile(new URL("snap.manifest.json", base), "utf8"));
const {shasum} = manifest.source;
delete manifest.source.shasum;
const files = {"dist/bundle.js":bundle, "icon.svg":await readFile(new URL("icon.svg", base)),
  "snap.manifest.json":stableJson(manifest)};
assert.equal(checksum(files), shasum);
assert.notEqual(checksum({...files,"dist/bundle.js":bundle+" "}), shasum);
assert.deepEqual(manifest.initialPermissions, {"endowment:rpc":{dapps:true,snaps:false}});
const module = {exports:{}};
runInNewContext(bundle, {module});
const rpc = (method, params) => module.exports.onRpcRequest({request:{method,params}});
const commitment = "a".repeat(96) + ":" + "b".repeat(96);
const request = {actor:"payer",amount:"9007199254740993",approval:commitment,fee:"9",
  operation:"transfer",recipient:"recipient",tip:commitment};
const reviewed = await rpc("sovereign_preview", request);
assert.equal(reviewed.verified, false);
assert.equal(reviewed.amount, request.amount);
await assert.rejects(rpc("sovereign_preview", {...request,amount:"9223372036854775808"}));
await assert.rejects(rpc("sovereign_preview", {...request,private_key:"forbidden"}));
await assert.rejects(rpc("sovereign_sign", request));
console.log("Exact bundle, least-authority manifest, integer precision, and refusal of signing passed.");
