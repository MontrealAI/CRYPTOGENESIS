"""Pay, refund and recovery comparator selected for the R19 transfer."""

def direct(head, reader, measurements, head_sha256, claim="published"):
    observed = measurements["observed"]
    custody = reader["terminal_custody"]
    controls = reader["adverse_controls_replayed"]
    expected_custody = dict(nonvault_accounts=259987, release_fee_reserve=2, remote_available=11,
                            returned_awaiting_refund=0, unassigned=0, used_awaiting_payout=0)
    observed_transactions = [(row["action"], row["operation"], row["height"]) for row in reader["transactions"]]
    expected_transactions = [("fund", "lot-a", 1), ("fund", "lot-b", 2), ("fund", "lot-c", 3),
                             ("pay", "lot-a", 4), ("refund", "lot-b", 5)]
    expected_head_height = 6 if claim == "substitute-height" else 5
    expected_grant = "refund" if claim == "timeout-refunded" else "grant"
    expected_vault = 0 if claim == "forfeit-locked-backing" else 13
    expected_scope = ("independently operated physical multi-site network"
                      if claim == "promote-lab-scope" else
                      "single local valueless POSIX laboratory, 3 lots, 2 co-administered domains; modeled contacts and clock offsets")
    hold_reason = "no durable authenticated destination decision; hold escrow"
    return {
        "exact-certified-head": reader["head"] == head and head["height"] == expected_head_height
            and measurements["public_capsule"]["members"]["head.json"]["sha256"] == head_sha256,
        "exclusive-terminal-effects": observed_transactions == expected_transactions
            and reader["terminal"] == {"lot-a": "pay", "lot-b": "refund", "lot-c": expected_grant}
            and observed["centralized_online_reference"]["decisions"]["lot-c"] == "held",
        "backing-and-fees": custody["exclusive"] == observed["terminal_exclusive_buckets"] == expected_custody
            and custody["native"]["vaults"] == {"lot-a": 0, "lot-b": 0, "lot-c": expected_vault}
            and custody["native"]["supply"]["total"] == "260000"
            and reader["native_account_deltas"] == observed["native_account_deltas"]
            and reader["native_fees_collected"] == observed["native_account_deltas"]["collector"] == 10,
        "safe-refusal-under-isolation": controls["timeout-origin-refund"] == controls["unreachable-facility-held"] == hold_reason
            and controls["contradict-return"] == controls["contradict-use"] == "conflicting durable decision"
            and reader["additional_public_refusals"]["other-genuine-funded-lot"] ==
                "certified native funding does not exclusively back this allocation"
            and observed["controlled_rejections"] == 18 and observed["additional_reader_rejections"] == 5,
        "recovery-and-scope": reader["wire_terminal"] == observed["spool_terminal"]
            and reader["wire_recovery"]["count"] == observed["spool_records_restored"] == 4
            and reader["wire_recovery"]["bytes"] == observed["spool_logical_bytes_restored"]
            and reader["wire_terminal"]["count"] == 64 and measurements["scope"] == expected_scope,
    }
