// Built against the pinned wallet-adapters/browser modules. All operations
// stay local. No mnemonic input, signing, registration, balance or storage API.
import { entropyToMnemonic } from "@scure/bip39";
import { wordlist } from "@scure/bip39/wordlists/english.js";
import { clearKeys, deriveKeys } from "./keys.mjs";
import { receivingCard } from "./wallet.mjs";
import { check, encode } from "./wire.mjs";

const genesis = TEST_Y_GENESIS;
const chain = TEST_Y_CHAIN;
// v1 is a single fixed-length format. All fields through the IV are AAD.
// Random salt [16] | random IV [12] | encrypted entropy [32] | GCM tag [16].
const header = encode("SOVEREIGN/TEST-Y/identity-backup/v1\0" + genesis + "\0" + chain + "\0");
const ivAt = header.length + 16;
const payloadAt = ivAt + 12;
const size = payloadAt + 32 + 16;

function requireLocal() {
  check(globalThis.location?.protocol === "file:" && ["", "localhost"].includes(location.hostname) &&
    globalThis.crypto?.subtle &&
    typeof crypto.getRandomValues === "function" && typeof String.prototype.isWellFormed === "function",
    "environment");
}

function describe(entropy) {
  // The backup passphrase never enters the wallet's derivation. The standard
  // adapter turns index 0 into a native dual-key account and receive-card digest.
  // JS strings cannot be erased reliably. No phrase or key is returned or saved.
  const keys = deriveKeys(entropyToMnemonic(entropy, wordlist), "", chain, 0);
  try {
    const { account, fingerprint } = receivingCard(chain, keys);
    return { account, fingerprint };
  } finally {
    clearKeys(keys);
  }
}

function passwordBytes(input) {
  check(typeof input === "string" && input.length <= 1024 && input.isWellFormed(), "passphrase");
  const value = input.normalize("NFC");
  const count = [...value].length;
  check(count >= 16 && count <= 256 && value.trim() === value &&
    !/[\p{Cc}\p{Cf}\p{Zl}\p{Zp}]/u.test(value) &&
    new Set(value.replace(/\s/gu, "")).size >= 8, "passphrase");
  return encode(value);
}

function accepts(passphrase) {
  try {
    passwordBytes(passphrase).fill(0);
    return true;
  } catch {
    return false;
  }
}

async function backupKey(passphrase, bytes, usage) {
  const raw = passwordBytes(passphrase);
  let material;
  try {
    material = await crypto.subtle.importKey("raw", raw, "PBKDF2", false, ["deriveKey"]);
  } finally {
    raw.fill(0);
  }
  return crypto.subtle.deriveKey({
    name: "PBKDF2", hash: "SHA-256", iterations: 600000,
    salt: bytes.subarray(header.length, ivAt),
  }, material, { name: "AES-GCM", length: 256 }, false, [usage]);
}

function params(bytes) {
  return { name: "AES-GCM", iv: bytes.subarray(ivAt, payloadAt),
    additionalData: bytes.subarray(0, payloadAt), tagLength: 128 };
}

async function create(passphrase) {
  requireLocal();
  const backup = new Uint8Array(size);
  backup.set(header);
  crypto.getRandomValues(backup.subarray(header.length, payloadAt));
  const key = await backupKey(passphrase, backup, "encrypt");
  const entropy = crypto.getRandomValues(new Uint8Array(32));
  try {
    const ciphertext = await crypto.subtle.encrypt(params(backup), key, entropy);
    backup.set(new Uint8Array(ciphertext), payloadAt);
    return { ...describe(entropy), backup };
  } finally {
    entropy.fill(0);
  }
}

async function recover(backup, passphrase) {
  requireLocal();
  let entropy;
  try {
    check(backup instanceof Uint8Array && backup.byteLength === size);
    const bytes = new Uint8Array(backup);
    check(header.every((byte, i) => bytes[i] === byte));
    const key = await backupKey(passphrase, bytes, "decrypt");
    entropy = new Uint8Array(await crypto.subtle.decrypt(params(bytes), key, bytes.subarray(payloadAt)));
    return describe(entropy);
  } catch {
    throw new Error("backup");
  } finally {
    entropy?.fill(0);
  }
}

globalThis.testIdentity = Object.freeze({ create, recover, accepts, genesis, chain, size });
