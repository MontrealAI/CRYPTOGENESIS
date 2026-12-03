"""Defensive known-answer controls over the public certified R01 campaign; this module handles no secret."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import codec, ledger
from cryptogenesis.node import Store
from qualification import civilization_assurance as roles
from qualification.checkpoint_sync import state_head
from qualification.civilization_assurance_reader import check, read, role_signature
from qualification.native_history import NativeHistory, restore, seal_reader


def exercise(campaign, signed_roles, verified):
    expected = verified["selected_head"]
    funded = verified["funded"]
    read_seal = seal_reader(campaign / "seals")
    genesis = read(campaign / "genesis.json")
    first = read_seal(1)
    first_block = first["native_block"]
    (first_packet,) = first_block["body"]["transactions"]
    actor = first_packet["body"]["actor"]
    original = NativeHistory(
        genesis, funded["chain_id"], read_seal, retain_blocks=False
    )
    controls = {}

    def refused(name, fn, kind):
        before = state_head(original.ledger)
        try:
            fn()
        except (OSError, ValueError, KeyError) as error:
            check(
                state_head(original.ledger) == before,
                "a refused check changed the keyless observer",
            )
            controls[name] = {
                "disposition": "refused",
                "layer": kind,
                "observed_error": str(error),
                "unchanged_local_head": True,
            }
        else:
            raise ValueError("unexpected admission by " + name)

    def altered(value):
        return ("1" if value[0] != "1" else "2") + value[1:]

    try:
        unauthorized = deepcopy(first_packet)
        other = next(row for row in verified["actions"] if row["actor"] != actor)
        (other_packet,) = read_seal(other["height"])["native_block"]["body"][
            "transactions"
        ]
        unauthorized["signatures"] = other_packet["signatures"]
        refused(
            "unrelated-enrolled-sponsor-signatures",
            lambda: original.ledger.prepare_block([unauthorized]),
            "native ledger",
        )
        wrong = deepcopy(first_packet)
        wrong["body"]["payload"]["input"]["spec"] = altered(
            wrong["body"]["payload"]["input"]["spec"]
        )
        refused(
            "changed-funding-specification-on-original-signed-packet",
            lambda: original.ledger.prepare_block([wrong]),
            "native ledger",
        )
        native_policy = original.ledger.state["accounts"][actor]["policy"]
        record = read(
            signed_roles
            / "receipts"
            / actor
            / f"{first_packet['body']['nonce']:08d}.json"
        )
        inappropriate = dict(record["statement"], administrators=2)
        refused(
            "altered-common-administration-disclosure",
            lambda: role_signature(
                original.ledger.crypto,
                native_policy,
                record["receipt_signatures"],
                roles.DOMAIN + codec.canonical(inappropriate),
            ),
            "enrolled signature domain",
        )
        refused(
            "role-receipt-used-as-native-transaction-authorization",
            lambda: role_signature(
                original.ledger.crypto,
                native_policy,
                record["receipt_signatures"],
                ledger.tx_message(first_packet["body"]),
            ),
            "enrolled signature domain",
        )
        refused(
            "substituted-native-genesis",
            lambda: NativeHistory(genesis, altered(funded["chain_id"]), read_seal),
            "native history",
        )
        refused(
            "stale-height-below-funded-floor",
            lambda: original.advance(
                funded["height"] - 1,
                ledger.block_id(
                    read_seal(funded["height"] - 1)["native_block"]["body"]
                ),
                checkpoint=funded,
            ),
            "native checkpoint",
        )
        refused(
            "different-funding-tip-at-correct-height",
            lambda: original.advance(
                funded["height"],
                funded["block_id"],
                checkpoint={**funded, "block_id": altered(funded["block_id"])},
            ),
            "native checkpoint",
        )
        refused(
            "substituted-terminal-block",
            lambda: original.advance(
                expected["height"], altered(expected["block_id"]), checkpoint=funded
            ),
            "native checkpoint",
        )

        def broken_seal(number):
            item = read_seal(number)
            if number == 1:
                item["native_block"]["certificate"] = {}
            return item

        def try_broken():
            damaged = NativeHistory(
                genesis, funded["chain_id"], broken_seal, retain_blocks=False
            )
            try:
                damaged.advance(1, ledger.block_id(first_block["body"]))
            finally:
                check(
                    damaged.ledger.height == 0,
                    "damaged public certificate changed its observer",
                )
                damaged.close()

        refused("missing-committee-certificate", try_broken, "native certified history")

        def interrupted(number):
            if number == funded["height"]:
                raise OSError("deliberate missing final record in first restoration")
            return read_seal(number)

        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            destination = base / "observer"
            partial = NativeHistory(
                genesis, funded["chain_id"], interrupted, retain_blocks=False
            )
            try:
                refused(
                    "interrupted-keyless-restoration",
                    lambda: restore(
                        partial, expected["height"], expected["block_id"], destination
                    ),
                    "actual keyless observer storage",
                )
                check(
                    not destination.exists() and partial.ledger.height == 0,
                    "incomplete recovery exposed a partial store",
                )
            finally:
                partial.close()
            restore(original, expected["height"], expected["block_id"], destination)
            opened = Store(destination, genesis, crypto=original.ledger.crypto)
            try:
                control_head = state_head(opened.ledger)
                check(
                    control_head == expected and opened._pinned_validator is None,
                    "cold observer restart differs from the independently retained head",
                )
            finally:
                opened.close()
            controls["recovery-on-retained-archive-after-interruption"] = {
                "disposition": "verified",
                "layer": "actual keyless observer storage",
                "height": control_head["height"],
                "state_root": control_head["state_root"],
                "validator_identity": None,
                "reopened": True,
            }
        refused(
            "original-signed-transaction-replayed-after-settlement-or-funding",
            lambda: original.ledger.prepare_block([first_packet]),
            "native ledger",
        )
        return controls
    finally:
        original.close()
