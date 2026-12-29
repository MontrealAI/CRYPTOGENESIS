// Run npm ci --ignore-scripts --no-audit --no-fund in wallet-adapters/browser.
// Run node build.mjs [path/to/wallet-adapters/browser] [path/to/ledger/genesis.json]
// from this directory, then run node test.mjs. No network is used at build time.
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";
import { join, resolve } from "node:path";

const here = fileURLToPath(new URL(".", import.meta.url));
const modules = resolve(process.argv[2] ?? join(here, "../../../../wallet-adapters/browser"));
const genesisPath = resolve(process.argv[3] ?? join(here, "../../ledger/genesis.json"));
const hashes = {
  "package.json": "7be3715638901ba7801f227e343a67f46765af23afe7024061279f94d90c1a78",
  "package-lock.json": "c0d57d7cd7a1c2cea5a2c2db0e8672e27c76e5f1875b4812a598c50464cbf3c8",
  "authority.mjs": "2ec6783eefdddf5cc5f156b23e2c75844fc25a8c5de661a7ec905db9b15a2d6a",
  "checkpoint.mjs": "f89e67ba5cc80a0e76645784a767c8e219b4412e54f812dd269243b2a4dc732a",
  "keys.mjs": "62466275863ebc98f4bc079cb2628d7e6d83ebbf3d3a45d65386ec6709475637",
  "opening.mjs": "14b8dc995262c3ae6de5ba265808d47b0e61e2ff50d1e3b8cf73023887f741ce",
  "wallet.mjs": "c9938f1c685ed73f01983d31628a30107df9cb447cf5564f0be63e5cef921374",
  "wire.mjs": "30f7630b92dc4f4c9f350d3a2c4a7b6c4a4c573453aa7b216bd703a2a9390a7d",
};
function pinned(path, expected) {
  const bytes = readFileSync(path);
  if (createHash("sha256").update(bytes).digest("hex") !== expected) {
    throw new Error("Unrecognized source or Genesis file");
  }
  return bytes;
}
for (const [name, expected] of Object.entries(hashes)) pinned(join(modules, name), expected);
const genesis = "49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8";
const text = pinned(genesisPath, genesis).toString("utf8");
const { canonical, digest, parseWire } = await import(pathToFileURL(join(modules, "wire.mjs")));
const record = parseWire(text);
if (canonical(record) !== text) throw new Error("Noncanonical Genesis");
const chain = digest("genesis", record);
const { build } = createRequire(join(modules, "package.json"))("esbuild");
const result = await build({
  absWorkingDir: modules,
  stdin: { contents: readFileSync(join(here, "identity.mjs"), "utf8"), resolveDir: modules },
  define: { TEST_Y_GENESIS: JSON.stringify(genesis), TEST_Y_CHAIN: JSON.stringify(chain) },
  bundle: true, minify: true, platform: "browser", format: "iife", target: "es2022",
  legalComments: "none", write: false, metafile: true,
});
const js = result.outputFiles[0].text;
if (/<\/script/i.test(js)) throw new Error("Unsafe inline delimiter");
const dependencies = new Set();
for (const name of Object.keys(result.metafile.inputs)) {
  if (name.startsWith("node_modules/")) dependencies.add(name.split("/").slice(1, 3).join("/"));
}
const notices = [...dependencies].sort().map(dep => {
  const dir = join(modules, "node_modules", dep);
  const meta = JSON.parse(readFileSync(join(dir, "package.json")));
  return dep + " " + meta.version + "\n\n" + readFileSync(join(dir, "LICENSE"), "utf8").trimEnd();
});
writeFileSync(join(here, "../notices.txt"), notices.join("\n\n") + "\n");
writeFileSync(join(here, "../identity.js"), js);
