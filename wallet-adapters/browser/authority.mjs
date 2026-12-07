import { algorithms, publicBytes, verifySignature } from "./keys.mjs";
import { check, fields, identityPattern, integer, matches, object } from "./wire.mjs";

export function dualKeys(keys, distinct = new Set()) {
  fields(keys, algorithms);
  for (const name of algorithms) {
    publicBytes(name, keys[name]);
    check(!distinct.has(keys[name]), "authority");
    distinct.add(keys[name]);
  }
}

export function verifyQuorum(roster, approvals, threshold, message) {
  object(approvals);
  check(BigInt(Object.keys(approvals).length) >= threshold, "quorum");
  for (const [name, bundle] of Object.entries(approvals)) {
    check(Object.hasOwn(roster, name), "quorum");
    fields(bundle, algorithms);
    for (const algorithm of algorithms) {
      check(verifySignature(algorithm, roster[name][algorithm], bundle[algorithm], message), "signature");
    }
  }
}

export function validateRoster(roster, threshold, min, max, strict) {
  const names = Object.keys(object(roster));
  check(names.length >= min && names.length <= max, "authority");
  check(names.every((name) => matches(name, identityPattern)), "authority");
  const required = strict ? Math.floor(names.length * 2 / 3) + 1 : Math.floor(names.length / 2) + 1;
  integer(threshold, BigInt(required), BigInt(names.length));
  return names;
}
