import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js";
import { slh_dsa_sha2_128f } from "@noble/post-quantum/slh-dsa.js";
import { hmac } from "@noble/hashes/hmac.js";
import { sha512 } from "@noble/hashes/sha2.js";
import { concatBytes, hexToBytes } from "@noble/hashes/utils.js";
import { generateMnemonic, mnemonicToSeedSync, validateMnemonic } from "@scure/bip39";
import { wordlist } from "@scure/bip39/wordlists/english.js";
import { check, commitmentPattern, encode, matches, shaHex } from "./wire.mjs";

const suites = {
  "ml-dsa-65": { signer: ml_dsa65, header: "308207b2300b0609608648016503040312038207a100" },
  "slh-dsa-sha2-128f": { signer: slh_dsa_sha2_128f, header: "3030300b0609608648016503040315032100" },
};
export const algorithms = Object.keys(suites);
const context = encode("CRYPTOGENESIS-v1");
const derivationSalt = encode("MONTREAL.AI/SOVEREIGN-KEY-ONE/recovery/v1");

export function b64(bytes) {
  return btoa(String.fromCharCode(...bytes));
}

function unbase64(value, size) {
  check(typeof value === "string" && value.length === 4 * Math.ceil(size / 3));
  const decoded = Uint8Array.from(atob(value), (character) => character.charCodeAt(0));
  check(decoded.length === size && b64(decoded) === value);
  return decoded;
}

export function publicBytes(algorithm, encoded) {
  check(Object.hasOwn(suites, algorithm));
  const { signer, header } = suites[algorithm];
  const prefix = hexToBytes(header);
  const decoded = unbase64(encoded, prefix.length + signer.lengths.publicKey);
  check(prefix.every((byte, index) => byte === decoded[index]));
  return decoded.subarray(prefix.length);
}

export function publicString(algorithm, raw) {
  return b64(concatBytes(hexToBytes(suites[algorithm].header), raw));
}

export function verifySignature(algorithm, publicKey, signature, message) {
  const raw = publicBytes(algorithm, publicKey);
  const signer = suites[algorithm].signer;
  return signer.verify(unbase64(signature, signer.lengths.signature), message, raw, { context });
}

export function signByFamily(algorithm, key, message) {
  const { signer } = suites[algorithm];
  const signature = b64(signer.sign(message, key.secretKey, { context }));
  check(verifySignature(algorithm, publicString(algorithm, key.publicKey), signature, message), "signature");
  return signature;
}

export function signMessage(keys, message) {
  return Object.fromEntries(algorithms.map((algorithm) => [algorithm, signByFamily(algorithm, keys[algorithm], message)]));
}

export function makeWords() {
  return generateMnemonic(wordlist, 256);
}

export function deriveKeys(words, secret, chain, index = 0) {
  check(matches(chain, commitmentPattern) && Number.isInteger(index) && index >= 0 && index < 2 ** 31);
  check(typeof words === "string" && words.length <= 1024, "words");
  const phrase = words.normalize("NFKD").trim().split(/\s+/u).join(" ");
  check(phrase.split(" ").length === 24 && validateMnemonic(phrase, wordlist), "words");
  check(typeof secret === "string" && secret.isWellFormed() && encode("mnemonic" + secret.normalize("NFKD")).length <= 4096, "secret");
  const seed = mnemonicToSeedSync(phrase, secret);
  const prk = hmac(sha512, derivationSalt, seed);
  seed.fill(0);
  const position = new Uint8Array(4);
  new DataView(position.buffer).setUint32(0, index);
  const prefix = concatBytes(encode("SOVEREIGN/native-key/v1\0" + chain + "\0"), position, Uint8Array.of(0));
  const keys = Object.create(null);
  try {
    for (const algorithm of algorithms) {
      const signer = suites[algorithm].signer;
      const block = hmac(sha512, prk, concatBytes(prefix, encode(algorithm), Uint8Array.of(1)));
      try {
        keys[algorithm] = signer.keygen(block.subarray(0, signer.lengths.seed));
      } finally {
        block.fill(0);
      }
    }
    return keys;
  } catch (error) {
    clearKeys(keys);
    throw error;
  } finally {
    prk.fill(0);
  }
}

export function clearKeys(keys) {
  if (keys) for (const key of Object.values(keys)) key.secretKey.fill(0);
}

export function publicKeys(keys) {
  return Object.fromEntries(algorithms.map((name) => [name, publicString(name, keys[name].publicKey)]));
}

export function initialAccount(chain, keys) {
  const identity = [encode("SOVEREIGN/native-account/v1\0" + chain)];
  for (const name of algorithms) {
    const bytes = unbase64(publicString(name, keys[name].publicKey),
      hexToBytes(suites[name].header).length + keys[name].publicKey.length);
    const length = new Uint8Array(4);
    new DataView(length.buffer).setUint32(0, bytes.length);
    identity.push(encode("\0" + name + "\0"), length, bytes);
  }
  return shaHex(concatBytes(...identity));
}
