import { sha256, sha384 } from "@noble/hashes/sha2.js";
import { sha3_384 } from "@noble/hashes/sha3.js";
import { bytesToHex, concatBytes } from "@noble/hashes/utils.js";

export const wireLimit = 2 * 1024 * 1024;
export const maxInteger = (1n << 63n) - 1n;
export const encode = (text) => new TextEncoder().encode(text);
export const shaHex = (bytes) => bytesToHex(sha256(bytes));

export function check(condition, code = "format") {
  if (!condition) throw new Error(code);
}

export function object(value) {
  check(value !== null && typeof value === "object" && !Array.isArray(value));
  return value;
}

export function fields(value, keys) {
  object(value);
  check(Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key)));
}

export function integer(value, min = 0n, max = maxInteger) {
  check(typeof value === "bigint" && value >= min && value <= max);
  return value;
}

export function matches(value, pattern) {
  return typeof value === "string" && pattern.test(value);
}

export const commitmentPattern = /^[0-9a-f]{96}:[0-9a-f]{96}$/;
export const accountPattern = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$/;
export const identityPattern = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;

function quote(value) {
  check(value.length <= 262144 && /^[\x00-\x7f]*$/.test(value));
  return JSON.stringify(value).replace(/\x7f/g, "\\u007f");
}

export function canonical(value) {
  let budget = 20000;
  function format(item, depth) {
    check(--budget >= 0 && depth <= 24);
    if (item === null || typeof item === "boolean") return String(item);
    if (typeof item === "string") return quote(item);
    if (typeof item === "bigint") return integer(item, -maxInteger).toString();
    if (Array.isArray(item)) return "[" + item.map((entry) => format(entry, depth + 1)).join(",") + "]";
    object(item);
    return "{" + Object.keys(item).sort().map((key) => {
      check(--budget >= 0 && depth < 24);
      return quote(key) + ":" + format(item[key], depth + 1);
    }).join(",") + "}";
  }
  const result = format(value, 0);
  check(result.length <= wireLimit);
  return result;
}

export function parseWire(text) {
  check(typeof text === "string" && encode(text).length <= wireLimit);
  let offset = 0;
  let budget = 20000;
  const whitespace = /[ \r\n\t]*/y;
  const string = /"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"/y;
  const token = /(?:-?(?:0|[1-9]\d*)|true|false|null)/y;
  function scan(pattern) {
    pattern.lastIndex = offset;
    const match = pattern.exec(text);
    if (match) offset = pattern.lastIndex;
    return match?.[0];
  }
  function readString() {
    const source = scan(string);
    check(source !== undefined);
    const value = JSON.parse(source);
    quote(value);
    return value;
  }
  function take(symbol) {
    scan(whitespace);
    if (text[offset] !== symbol) return false;
    offset++;
    return true;
  }
  function read(depth) {
    check(--budget >= 0 && depth <= 24);
    scan(whitespace);
    if (text[offset] === '"') return readString();
    if (take("{")) {
      const value = Object.create(null);
      if (take("}")) return value;
      do {
        check(--budget >= 0 && depth < 24);
        scan(whitespace);
        const key = readString();
        check(!Object.hasOwn(value, key) && take(":"));
        value[key] = read(depth + 1);
      } while (take(","));
      check(take("}"));
      return value;
    }
    if (take("[")) {
      const value = [];
      if (take("]")) return value;
      do { value.push(read(depth + 1)); } while (take(","));
      check(take("]"));
      return value;
    }
    const part = scan(token);
    check(part !== undefined && part.length <= 20);
    if (part === "true" || part === "false" || part === "null") return JSON.parse(part);
    return integer(BigInt(part), -maxInteger);
  }
  const result = read(0);
  scan(whitespace);
  check(offset === text.length);
  return result;
}

export function transcript(domain, value) {
  return concatBytes(encode(domain + "\0"), encode(canonical(value)));
}

export function digest(domain, value) {
  const input = transcript("CRYPTOGENESIS/digest/v1\0" + domain, value);
  return bytesToHex(sha384(input)) + ":" + bytesToHex(sha3_384(input));
}
