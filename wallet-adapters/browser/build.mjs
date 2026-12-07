import { build } from "esbuild";
import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { resolve, join } from "node:path";
import { parseArgs } from "node:util";
import { verifyProfile } from "./checkpoint.mjs";
import { canonical, parseWire, wireLimit } from "./wire.mjs";

const root = import.meta.dirname;
const { values, positionals } = parseArgs({ options: {
  profile: { type: "string" },
  "profile-pin": { type: "string" },
}, allowPositionals: true });
if (positionals.length > 1 || (values.profile === undefined) !== (values["profile-pin"] === undefined)) {
  throw new Error("Usage: node build.mjs [output] [--profile path --profile-pin commitment]");
}
const output = resolve(positionals[0] ?? "dist");
const source = execFileSync("git", ["rev-parse", "HEAD"], { cwd: root, encoding: "ascii" }).trim();
if (!/^[a-f0-9]{40}$/.test(source)) throw new Error("Expected an exact source commit");
const changes = execFileSync("git", ["status", "--porcelain", "--untracked-files=normal", "--", "."],
  { cwd: root, encoding: "utf8" });
if (changes) throw new Error("Build from a clean browser wallet source checkout");
const input = (name) => readFile(join(root, name), "utf8");
const digest = (bytes, encoding) => createHash("sha256").update(bytes).digest(encoding);
const hash = (bytes) => "'sha256-" + digest(bytes, "base64") + "'";
const safe = (line) => line.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
const licenses = ["@noble/post-quantum", "@noble/hashes", "@noble/curves", "@noble/ciphers", "@scure/bip39"];
const notices = await Promise.all(licenses.map(async (name) => name + "\n" + await input(join("node_modules", name, "LICENSE"))));
const credits = '<details class="notices"><summary data-t="notices">Bundled software notices</summary><pre>' +
  safe(notices.join("\n\n")) + "</pre></details>";
const css = (await input("style.css")).replace(/\r\n/g, "\n");
let network = "";
if (values.profile !== undefined) {
  const profile = parseWire(new TextDecoder("utf-8", { fatal: true }).decode(await readFile(values.profile)));
  const pin = values["profile-pin"];
  verifyProfile(profile, pin);
  const data = canonical(profile).replaceAll("<", "\\u003c");
  if (Buffer.byteLength(data) > wireLimit) throw new Error("Bundled network profile is too large");
  network = '<script type="application/json" id="bundled-network" data-pin="' + pin + '">' + data + '</script>';
}
await mkdir(output, { recursive: true });
const checksums = [];
for (const [entry, template, product, connect] of [
  ["app.mjs", "wallet.html", "browser.html", "'none'"],
  ["relay.mjs", "relay.html", "browser-relay.html", "https:"],
]) {
  const { outputFiles } = await build({
    absWorkingDir: root, entryPoints: [entry], bundle: true, write: false,
    platform: "browser", format: "iife", target: "es2022", charset: "utf8", legalComments: "none",
    minify: true,
  });
  const js = outputFiles[0].text;
  if (/<\/script/i.test(js)) throw new Error("Unsafe inline script delimiter");
  const policy = "default-src 'none'; script-src " + hash(js) + "; style-src " + hash(css) +
    "; connect-src " + connect + "; form-action 'none'; object-src 'none'; base-uri 'none'";
  const replacements = { __POLICY__: policy, __STYLE__: css, __NOTICES__: credits, __SCRIPT__: js, __NETWORK__: network };
  const html = (await input(template)).replace(/\r\n/g, "\n")
    .replace(/__(?:POLICY|STYLE|NOTICES|SCRIPT|NETWORK)__/g, (marker) => replacements[marker]);
  const name = "SOVEREIGN-WALLET-" + source.slice(0, 12) + "-" + product;
  await writeFile(join(output, name), html);
  checksums.push(digest(html, "hex") + "  " + name);
}
await writeFile(join(output, "SHA256SUMS"), checksums.join("\n") + "\n");
