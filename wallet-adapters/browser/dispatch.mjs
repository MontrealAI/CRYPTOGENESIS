// Public TEST relay only. No envelope, account, private material or authority in storage.
import { freshCheckpoint } from "./checkpoint.mjs";
import { canonical, encode, integer, matches, shaHex } from "./wire.mjs";
import { transactionPattern } from "./settlement.mjs";

export function slot(body) {
  return shaHex(encode(canonical([body.chain_id, body.actor, body.nonce])));
}

// Keep the confirmed user action stable only until the journal commits. The
// network request starts after commit, with no transaction held during I/O.
export class DispatchGuard {
  pending = false;

  async reserve(controls, write) {
    if (this.pending) throw new Error("journal");
    const active = Array.from(controls).filter((element) => !element.disabled);
    this.pending = true;
    try {
      for (const element of active) element.disabled = true;
      return await write();
    } finally {
      for (const element of active) element.disabled = false;
      this.pending = false;
    }
  }
}

// Only a verified sender proof still at the session's latest witnessed floor
// can authorize replacing an expired attempt. Its freshness can lapse while
// a tab is open or waiting for a different tab's transaction.
export function replacementProof(network, checkpoint, previous, now) {
  if (!checkpoint || checkpoint.statement !== previous) return;
  try {
    freshCheckpoint(network, checkpoint.statement, now);
    return checkpoint;
  } catch {
    return undefined;
  }
}

// A new envelope for an expired slot is safe only when a verified proof shows
// the same account nonce still unused at or beyond the old expiry height.
export function replaceable(record, body, checkpoint) {
  if (record === undefined) return true;
  if (!matches(record?.id, transactionPattern)) throw new Error("journal");
  const expiry = integer(record.expiry, 1n);
  return !!checkpoint && checkpoint.statement.chain_id === body.chain_id &&
    checkpoint.statement.height >= expiry &&
    checkpoint.accounts[body.actor]?.nonce === body.nonce &&
    body.valid_until > checkpoint.statement.height;
}

export async function dispatchRecord(body, currentProof, id) {
  const key = slot(body);
  try {
    const db = await new Promise((resolve, reject) => {
      const req = indexedDB.open("sovereign-test-dispatch", 1);
      req.onupgradeneeded = () => req.result.createObjectStore("payments");
      req.onerror = req.onblocked = () => reject(new Error("journal"));
      req.onsuccess = () => resolve(req.result);
    });
    try {
      return await new Promise((resolve, reject) => {
        // A read/write transaction serializes competing tabs. Never issue a
        // network request until the write has committed, even on first use.
        const tx = db.transaction("payments", id ? "readwrite" : "readonly", { durability: "strict" });
        const store = tx.objectStore("payments");
        const read = store.get(key);
        let prior;
        read.onsuccess = () => {
          try {
            if (!replaceable(read.result, body, currentProof?.())) prior = read.result.id;
            else if (id) store.put({ id, expiry: body.valid_until }, key);
          } catch {
            tx.abort();
          }
        };
        tx.onabort = () => reject(new Error("journal"));
        tx.oncomplete = () => resolve(prior);
      });
    } finally {
      db.close();
    }
  } catch {
    throw new Error("journal");
  }
}
