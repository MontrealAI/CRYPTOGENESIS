// From repository root, run
// (cd wallet-adapters/browser && npm ci --ignore-scripts --no-audit --no-fund)
// node docs/test-y/source/build-proof.mjs
// node docs/test-y/source/test-proof.mjs
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import { join, resolve } from "node:path";

const here = fileURLToPath(new URL(".", import.meta.url));
const modules = resolve(process.argv[2] ?? join(here, "../../../wallet-adapters/browser"));
const pins = {
  "package.json": "7be3715638901ba7801f227e343a67f46765af23afe7024061279f94d90c1a78",
  "package-lock.json": "c0d57d7cd7a1c2cea5a2c2db0e8672e27c76e5f1875b4812a598c50464cbf3c8",
  "authority.mjs": "2ec6783eefdddf5cc5f156b23e2c75844fc25a8c5de661a7ec905db9b15a2d6a",
  "keys.mjs": "62466275863ebc98f4bc079cb2628d7e6d83ebbf3d3a45d65386ec6709475637",
  "wire.mjs": "30f7630b92dc4f4c9f350d3a2c4a7b6c4a4c573453aa7b216bd703a2a9390a7d",
};
for (const [name, expected] of Object.entries(pins)) {
  const actual = createHash("sha256").update(readFileSync(join(modules, name))).digest("hex");
  if (actual !== expected) throw new Error("Review adapter change before rebuilding " + name);
}
const { build } = createRequire(join(modules, "package.json"))("esbuild");
const result = await build({
  absWorkingDir: modules,
  stdin: { contents: readFileSync(join(here, "proof.mjs"), "utf8"), resolveDir: modules },
  bundle: true, minify: true, platform: "browser", format: "iife", write: false, metafile: true,
  banner: { js: "/*! TEST-Y H1-15 verification | source/proof.mjs | licenses in proof-notices.txt */" },
});
const dependencies = new Set();
for (const name of Object.keys(result.metafile.inputs)) {
  if (name.startsWith("node_modules/")) dependencies.add(name.split("/").slice(1, 3).join("/"));
}
const notices = [...dependencies].sort().map(dep => {
  const dir = join(modules, "node_modules", dep);
  const metadata = JSON.parse(readFileSync(join(dir, "package.json")));
  return dep + " " + metadata.version + "\n\n" + readFileSync(join(dir, "LICENSE"), "utf8").trimEnd();
});
writeFileSync(join(here, "../proof-notices.txt"), notices.join("\n\n") + "\n");
writeFileSync(join(here, "../proof.js"), result.outputFiles[0].contents);
