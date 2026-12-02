import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";

export function checksum(files) {
  const hash = createHash("sha256");
  for (const name of Object.keys(files).sort()) hash.update(createHash("sha256").update(files[name]).digest());
  return hash.digest("base64");
}

export function stableJson(value) {
  return JSON.stringify(value, (_, item) => item && typeof item === "object" && !Array.isArray(item)
    ? Object.fromEntries(Object.keys(item).sort().map(key => [key, item[key]]))
    : item);
}

const base = new URL(".", import.meta.url);
const source = await readFile(new URL("review.mjs", base), "utf8");
const bundle = source.replace("export async function onRpcRequest", "async function onRpcRequest") +
  "\nmodule.exports = { onRpcRequest };\n";
const packageData = JSON.parse(await readFile(new URL("package.json", base), "utf8"));
const manifest = {
  version:packageData.version,
  description:packageData.description,
  proposedName:"SOVEREIGN Wallet Review",
  repository:packageData.repository,
  source:{
    location:{npm:{filePath:"dist/bundle.js",iconPath:"icon.svg",packageName:packageData.name,registry:"https://registry.npmjs.org/"}}
  },
  initialPermissions:{"endowment:rpc":{dapps:true,snaps:false}},
  platformVersion:packageData.devDependencies["@metamask/snaps-sdk"],
  manifestVersion:"0.1"
};
manifest.source.shasum = checksum({
  "dist/bundle.js":bundle, "icon.svg":await readFile(new URL("icon.svg", base)),
  "snap.manifest.json":stableJson(manifest)
});
await mkdir(new URL("dist/", base), {recursive:true});
await writeFile(new URL("dist/bundle.js", base), bundle);
await writeFile(new URL("snap.manifest.json", base), JSON.stringify(manifest, null, 2) + "\n");
