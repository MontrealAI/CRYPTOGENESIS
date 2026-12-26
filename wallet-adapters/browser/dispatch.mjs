// Public TEST relay only. No envelope, account, private material or authority in storage.
import { canonical, encode, integer, matches, shaHex } from "./wire.mjs";
import { transactionPattern } from "./settlement.mjs";

export function slot(body) {
  return shaHex(encode(canonical([body.chain_id, body.actor, body.nonce])));
}

// A new envelope for an expired slot is safe only when a verified proof shows
// the same account nonce still unused at or beyond the old expiry height.
export function replaceable(record, body, checkpoint) {
  if (!record) return true;
  if (!matches(record.id, transactionPattern)) throw new Error("journal");
  const expiry = integer(record.expiry, 1n);
  return checkpoint?.statement.height >= expiry &&
    checkpoint.accounts[body.actor]?.nonce === body.nonce &&
    body.valid_until > checkpoint.statement.height;
}

export async function dispatchRecord(body, checkpoint, id) {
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
            if (!replaceable(read.result, body, checkpoint)) prior = read.result.id;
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
