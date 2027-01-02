def choose_proposal(self):
    ledger = self.rules.ledger
    pending = self.queue.pending()
    if isinstance(ledger, StandardNativeLedger) and ledger.committee_test:
        # A motion expires at its parent. Ordinary current-nonce transfers
        # remain admissible after a certified committee cutover.
        pending.sort(key=lambda item: item["body"]["kind"] != SOV_DYNAMIC_ROSTER_OPERATION)
    compute = ledger.compute_batch_policy
    if compute and pending and pending[0]["body"]["kind"] == "compute":
        from sovereign_compute.native import batchable, declared_fuel

        if batchable(pending[0]):
            selected, size, fuel = [], 2, 0
            for item in pending:
                if not batchable(item):
                    continue
                item_size = len(canonical(item)) + bool(selected)
                item_fuel = declared_fuel(item["body"]["payload"])
                if size + item_size > compute["bytes"] or fuel + item_fuel > compute["fuel"]:
                    if not selected:
                        break
                    continue
                selected.append(item)
                size += item_size
                fuel += item_fuel
                if len(selected) == compute["actions"]:
                    break
            if selected and len(selected) < compute["actions"] and monotonic() - self.started < compute["collect_ms"] / 1000:
                return None
            while len(selected) > 1:
                try:
                    proposal = self.store.prepare_live_block(selected)
                except ValueError:
                    # Individually admitted intents may conflict when ordered.
                    selected = selected[:len(selected) // 2]
                    continue
                commitment = self.rules.add(proposal)
                self.proposals[commitment] = proposal
                if self.rules.can_sign_proposal(self.keys, commitment):
                    return commitment
                break
    if ledger.native_batch_limit > 1 and pending and pending[0]["body"]["kind"] == "transfer":
        transfers, size, byte_full = [], 2, False
        for item in pending:
            if item["body"]["kind"] != "transfer":
                continue
            size += len(canonical(item)) + 1
            if size > MAX_NATIVE_BATCH_BYTES:
                byte_full = True
                break
            transfers.append(item)
            if len(transfers) == ledger.native_batch_limit:
                break
        collecting = monotonic() - self.started < ledger.native_batch_collection_seconds
        if len(transfers) < ledger.native_batch_limit and collecting and not byte_full:
            return None
        proposal = self.store.prepare_live_block(transfers)
        commitment = self.rules.add(proposal)
        self.proposals[commitment] = proposal
        if self.rules.can_sign_proposal(self.keys, commitment):
            return commitment
    for intent in pending:
        try:
            proposal = self.store.prepare_live_block([intent])
        except certified_time.AwaitingElapsedSlot:
            continue
        commitment = self.rules.add(proposal)
        self.proposals[commitment] = proposal
        if self.rules.can_sign_proposal(self.keys, commitment):
            return commitment
