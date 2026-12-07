import { sha256 } from "@noble/hashes/sha2.js";
import { bytesToHex } from "@noble/hashes/utils.js";
import { dualKeys, validateRoster, verifyQuorum } from "./authority.mjs";
import { check, commitmentPattern, digest, fields, integer, matches, transcript } from "./wire.mjs";

export const targets = {
  "web-browser": "browser.html",
  "web-relay": "browser-relay.html",
  "macos-arm64": "macos-arm64.dmg",
  "macos-x64": "macos-x64.dmg",
  "windows-x64": "windows-x64.exe",
  "linux-amd64": "linux-amd64.deb",
};
const commit = /^[0-9a-f]{40}$/;
const sha = /^[0-9a-f]{64}$/;

export function releaseManifest(policy, pin, approval, filename, target, now, previous) {
  fields(policy, ["schema", "minimum_sequence", "signers", "threshold"]);
  check(policy.schema === "cryptogenesis.wallet.release-policy.v1" &&
    matches(pin, commitmentPattern) && pin === digest("wallet-release-policy-v1", policy), "pin");
  const signers = validateRoster(policy.signers, policy.threshold, 3, 7, true);
  const distinct = new Set();
  for (const name of signers) dualKeys(policy.signers[name], distinct);
  fields(approval, ["manifest", "signatures"]);
  const manifest = approval.manifest;
  fields(manifest, ["schema", "sequence", "commit", "issued_at", "expires_at", "filename", "size", "sha256"]);
  check(manifest.schema === "cryptogenesis.wallet.release.v1" && matches(manifest.commit, commit) &&
    matches(manifest.sha256, sha), "format");
  check(Object.hasOwn(targets, target) && manifest.filename === filename &&
    filename === "SOVEREIGN-WALLET-" + manifest.commit.slice(0, 12) + "-" + targets[target], "target");
  const sequence = integer(manifest.sequence, integer(policy.minimum_sequence, 1n));
  const issued = integer(manifest.issued_at);
  const expires = integer(manifest.expires_at, issued + 1n, issued + 90n * 86400n);
  check(now >= issued && now < expires, "freshness");
  integer(manifest.size, 1n, 512n * 1024n * 1024n);
  const identity = digest("wallet-release-manifest-v1", manifest);
  if (previous) {
    fields(previous, ["policy", "sequence", "manifest", "verified_at"]);
    check(previous.policy === pin && matches(previous.manifest, commitmentPattern) &&
      now >= integer(previous.verified_at) && sequence >= integer(previous.sequence, 1n) &&
      (sequence !== previous.sequence || identity === previous.manifest), "rollback");
  }
  verifyQuorum(policy.signers, approval.signatures, policy.threshold,
    transcript("CRYPTOGENESIS/wallet-release/v1", manifest));
  return { policy: pin, sequence, manifest: identity, verified_at: now };
}

export async function verifyRelease(policy, pin, approval, file, target, now, previous) {
  const receipt = releaseManifest(policy, pin, approval, file.name, target, now, previous);
  check(approval.manifest.size === BigInt(file.size), "bytes");
  const hash = sha256.create();
  for await (const chunk of file.stream()) hash.update(chunk);
  check(bytesToHex(hash.digest()) === approval.manifest.sha256, "bytes");
  return { receipt, release: approval.manifest.commit, sha256: approval.manifest.sha256 };
}
