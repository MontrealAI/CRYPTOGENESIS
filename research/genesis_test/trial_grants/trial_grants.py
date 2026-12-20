"""Private two-wallet TEST trial. No listener, keys, signing or chain creation.

Use only at the isolated sponsor with a serialized, locally verified ledger.
Bind chain_id and the two ordered (account, public policy) pairs out of band
after wallet enrollment. Never accept this roster from a gateway. Hold that
binding immutable across restarts. The caller must journal the first signed
envelope before sending, and resend its exact bytes on an ambiguous result.
"""
from copy import deepcopy
import re

from cryptogenesis.ledger import canonical, proof_message, tx_message

FEES = {"collector": "fees", "transfer": 9, "registration": 14}
FAMILIES = {"ml-dsa-65", "slh-dsa-sha2-128f"}


def draft(chain, chain_id, roster, account):
    """Build the unique unsigned body for this slot until height 100."""
    if not re.fullmatch("[0-9a-f]{96}:[0-9a-f]{96}", chain_id) or chain.chain_id != chain_id:
        raise ValueError("unexpected TEST chain")
    genesis = chain.genesis
    if (genesis.get("native_asset") != {"symbol": "TEST", "decimals": 0}
            or genesis.get("native_fees") != FEES or not 0 <= chain.height < 100):
        raise ValueError("outside private trial")
    if len(roster) != 2 or roster[0][0] == roster[1][0]:
        raise ValueError("two distinct recipients required")
    seen = set()
    for name, policy in roster:
        if (not re.fullmatch("wallet-[a-z0-9]{1,48}", name)
                or set(policy) != {"keys", "threshold", "version"}
                or policy["threshold"] != 2 or policy["version"] != 1
                or set(policy["keys"]) != FAMILIES):
            raise ValueError("unexpected enrollment")
        for key in policy["keys"].values():
            if type(key) is not str or not key or key in seen:
                raise ValueError("duplicate or empty public key")
            seen.add(key)
    state = chain.state
    accounts = state["accounts"]
    sponsor = accounts["sponsor"]
    slot = sponsor["nonce"]
    if type(slot) is not int or slot not in (0, 1) or roster[slot][0] != account:
        raise ValueError("grant unavailable")
    if sponsor["policy"]["version"] != 1 or sponsor["balance"] != 9799 - slot * 114:
        raise ValueError("reconcile sponsor history")
    if slot and accounts.get(roster[0][0], {}).get("policy") != roster[0][1]:
        raise ValueError("reconcile first recipient")
    payload = dict(account=account, amount=100, policy=deepcopy(roster[slot][1]))
    body = chain.transaction("sponsor_account", "sponsor", payload, valid_for=100-chain.height)
    # Invoke the pinned v3.3.3 checks on a detached copy, including key reuse.
    chain._payment(state, body["kind"], body["actor"], body["payload"])
    return body


def checked_message(chain, chain_id, roster, body, proof):
    """Return sponsor signing input only after native recipient authorization."""
    expected = draft(chain, chain_id, roster, body["payload"]["account"])
    if canonical(expected) != canonical(body):
        raise ValueError("modified grant")
    chain._authorize(expected["payload"]["policy"], proof, proof_message(expected),
                     chain.state["retired_families"], all_keys=True)
    return tx_message(expected)
