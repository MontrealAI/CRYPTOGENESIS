"""Live native round progress with authenticated catch-up and bounded gossip."""

import time

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import LedgerError, _integer, _object, block_id

from .chained_peer import verify_phases
from .distributed_peer import check_packet, leader, verify_timeout
from .live_admission import LivePeer, LiveRoutes


PROGRESS = "/round-sync"
FIELDS = {"anchor", "timeout", "announcement", "prevote", "prior", "decision", "messages"}
DECISION = {"announcement", "proposal", "prevotes", "precommits", "prior_prevotes", "timeouts"}


class SafetyFault(RuntimeError):
    """Two incompatible certified statements violate the assumed fault bound."""


class SustainedPeer(LivePeer):
    """Persist the round floor, highest valid value and complete finality before release."""

    def __init__(self, identity, store, db, rules, server, queue, install):
        self.round_budget = rules.ledger.round_envelope_budget
        self.latest_prevote = None
        self.decision = None
        db.execute("CREATE TABLE IF NOT EXISTS prevote_certificates (number INTEGER PRIMARY KEY, record BLOB NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS peer_state (name TEXT PRIMARY KEY, record BLOB NOT NULL)")
        saved_proofs = [loads(raw) for (raw,) in db.execute("SELECT record FROM prevote_certificates ORDER BY number")]
        settled = db.execute("SELECT record FROM peer_state WHERE name='decision'").fetchone()
        restored = self._decode_decision(db, rules.anchor, settled[0]) if settled else None
        candidates = [item["announcement"] for item in saved_proofs]
        if restored is not None:
            candidates.append(restored["announcement"])
        super().__init__(identity, store, db, rules, server, queue, install, additional_announcements=candidates)
        if self.number and not self.quorum("timeout", self.number - 1):
            raise LedgerError("persisted round floor has no authenticated timeout quorum")
        for record in saved_proofs:
            self._check_prevote(record)
            self.latest_prevote = record
        if restored is not None:
            self.decision = restored
            self._check_decision(self.decision)
            if self.finality != self.decision["precommits"]:
                raise LedgerError("persisted finality differs from its round evidence")
        elif self.finality is not None:
            raise LedgerError("persisted finality is missing round evidence")
        self.publish()

    def _decode_decision(self, db, anchor, record):
        return loads(record, max_bytes=self.round_budget)

    def _encode_decision(self, decision):
        return canonical(decision, max_bytes=self.round_budget)

    def publish_announcements(self):
        # Version two publishes a single bounded frame with the referenced proofs.
        return

    def _wait_window(self, number):
        return self.number - 1 <= number <= self.number

    def receive(self, packet):
        if type(packet) is not dict:
            return
        number = packet.get("round")
        final_round = None if self.finality is None else self.finality["round"]
        if type(number) is int and not self._wait_window(number) and number != final_round:
            return
        if self.finality is None and packet.get("kind") == "application":
            return
        # Do not synthesize history before the durable round floor.
        if packet.get("kind") == "timeout" and type(number) is int and number < self.number:
            return
        super().receive(packet)

    def receive_announcement(self, record):
        if type(record) is dict and type(record.get("packet")) is dict:
            number = record["packet"].get("round")
            if type(number) is int and self._wait_window(number):
                super().receive_announcement(record)

    def _check_prevote(self, record):
        _object(record, {"announcement", "proof"}, "carried prevote quorum")
        route = LiveRoutes(self.rules.ledger, governed=True)
        route.announcement(record["announcement"])
        proof = record["proof"]
        if (proof["phase"] != "prevote" or proof["round"] != record["announcement"]["packet"]["round"]
                or proof["proposal"] != record["announcement"]["packet"]["proposal"]):
            raise LedgerError("carried prevotes do not bind the announced candidate")
        route.verify(proof)

    def _retain_prevote(self, record):
        self._check_prevote(record)
        number = record["proof"]["round"]
        old = self.db.execute("SELECT record FROM prevote_certificates WHERE number=?", (number,)).fetchone()
        if old:
            previous = loads(old[0])
            if previous["proof"]["proposal"] != record["proof"]["proposal"]:
                raise SafetyFault("conflicting authenticated prevote quorums")
            return
        super().receive_announcement(record["announcement"])
        if record["proof"]["proposal"] not in self.proposals:
            body = record["announcement"]["body"]
            self.rules.add(body)
            self.proposals[record["proof"]["proposal"]] = body
        self.db.execute("INSERT INTO prevote_certificates VALUES (?,?)", (number, canonical(record)))
        if self.latest_prevote is None or self.latest_prevote["proof"]["round"] < number:
            self.latest_prevote = record

    def _prevote_record(self, number, commitment):
        known = self.db.execute("SELECT record FROM prevote_certificates WHERE number=?", (number,)).fetchone()
        if known:
            record = loads(known[0])
            if record["proof"]["proposal"] == commitment:
                return record
        announcement = self.announcements.get(number)
        proof = super().proof("prevote", number, commitment)
        if announcement and proof and announcement["packet"]["proposal"] == commitment:
            return {"announcement": announcement, "proof": proof}

    def proof(self, phase, number, proposal):
        if phase == "prevote":
            record = self._prevote_record(number, proposal)
            return record["proof"] if record else None
        return super().proof(phase, number, proposal)

    def highest_prevote(self, ceiling):
        positions = {(number, c) for phase, number, c, _ in self.inbox
                     if phase == "prevote" and number <= ceiling}
        if self.latest_prevote:
            saved = self.latest_prevote["proof"]
            if saved["round"] <= ceiling:
                positions.add((saved["round"], saved["proposal"]))
        for number, commitment in sorted(positions, reverse=True):
            proof = self.proof("prevote", number, commitment)
            if proof:
                return proof

    def _check_decision(self, decision):
        _object(decision, DECISION, "native round decision")
        route = LiveRoutes(self.rules.ledger, governed=True)
        route.announcement(decision["announcement"])
        commitment = block_id(decision["announcement"]["body"])
        if decision["announcement"]["packet"] != decision["proposal"]:
            raise LedgerError("native decision proposal differs from the authenticated announcement")
        verify_phases(route, commitment, decision)

    def _retain_decision(self, decision):
        self._check_decision(decision)
        proof = decision["precommits"]
        if self.finality:
            if self.finality["proposal"] != proof["proposal"]:
                raise SafetyFault("conflicting native round decisions")
            return
        super().receive_announcement(decision["announcement"])
        if proof["proposal"] not in self.proposals:
            # The same scheduled leader can equivocate. A verified quorum
            # proves which candidate to apply even when we saw another first.
            body = decision["announcement"]["body"]
            self.rules.add(body)
            self.proposals[proof["proposal"]] = body
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("INSERT INTO peer_state VALUES ('decision', ?)", (self._encode_decision(decision),))
            super()._remember_finality(proof)
        self.decision = decision

    def _remember_finality(self, proof):
        number, commitment = proof["round"], proof["proposal"]
        announcement = self.announcements.get(number)
        prevotes = self.proof("prevote", number, commitment)
        timeouts = [self.quorum("timeout", number - 1)] if number else []
        if not announcement or not prevotes or not all(timeouts):
            return
        packet = announcement["packet"]
        prior = None if packet["prior"] == -1 else self.proof("prevote", packet["prior"], commitment)
        if packet["proposal"] != commitment or (packet["prior"] != -1 and prior is None):
            return
        self._retain_decision({"announcement": announcement, "proposal": packet, "timeouts": timeouts,
                               "prevotes": prevotes, "precommits": proof, "prior_prevotes": prior})

    def _decision_positions(self):
        return sorted({(number, commitment) for phase, number, commitment, _ in self.inbox
                       if phase == "precommit"})

    def cast(self, phase, proposal, proof=None):
        if phase == "precommit" and proof:
            record = self._prevote_record(self.number, proposal)
            if record:
                self._retain_prevote(record)
        announcement = self.announcements.get(self.number)
        self.rules.device_evidence = {"candidate": self.proposals[proposal], "announcement": announcement,
                                      "prevotes": proof, "timeout": self._entry_proof()}
        try:
            super().cast(phase, proposal, proof)
        finally:
            self.rules.device_evidence = None

    def _entry_proof(self):
        return self.quorum("timeout", self.number - 1) if self.number else []

    def send(self, kind, **fields):
        commitment = fields.get("proposal")
        prior = fields.get("prior", -1)
        self.rules.device_evidence = {
            "candidate": self.proposals.get(commitment), "announcement": None,
            "prevotes": self.proof("prevote", prior, commitment) if prior >= 0 else None,
            "timeout": self._entry_proof(),
        }
        try:
            super().send(kind, **fields)
        finally:
            self.rules.device_evidence = None

    def apply(self):
        self.store.device_decision = self.decision
        try:
            super().apply()
        finally:
            self.store.device_decision = None

    def _advance(self, proof):
        number = _integer(proof[0]["round"], self.number, self.round_limit - 1, "timeout round")
        verify_timeout(self.rules, number, proof)
        high = self.highest_prevote(self.number)
        if high:
            record = self._prevote_record(high["round"], high["proposal"])
            if record:
                self._retain_prevote(record)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            self.db.execute("DELETE FROM peer_timeouts")
            self.db.execute("INSERT INTO peer_timeouts VALUES (?, ?)", (number, canonical(proof)))
            self.db.execute("INSERT OR REPLACE INTO peer_state VALUES ('round', ?)", (number + 1,))
        self.number = number + 1
        self.timeout_quorums = {number: proof}
        self.inbox = {key: packet for key, packet in self.inbox.items()
                      if key[1] in (self.number - 1, self.number)}
        self.own = {key: packet for key, packet in self.own.items() if key[1] == self.number}
        self.started = time.monotonic()

    def _deadline(self):
        if self.number == self.round_limit:
            return float("inf")
        return self.round_wait * (2 ** min(self.number, 3))

    def receive_progress(self, frame):
        try:
            _object(frame, FIELDS, "native round progress frame")
            if frame["anchor"] != self.rules.anchor:
                return
            if type(frame["messages"]) is not list or len(frame["messages"]) > 6:
                return
            for name in ("prevote", "prior"):
                if frame[name] is not None:
                    self._retain_prevote(frame[name])
            if frame["decision"] is not None:
                self._retain_decision(frame["decision"])
            proof = frame["timeout"]
            if self.finality is None and type(proof) is list and proof:
                number = _integer(proof[0]["round"], 0, self.round_limit - 1, "peer timeout certificate round")
                if number >= self.number:
                    self._advance(proof)
            self.receive_announcement(frame["announcement"])
            for packet in frame["messages"]:
                self.receive(packet)
        except (ValueError, TypeError, KeyError):
            return

    def publish(self):
        current = self.announcements.get(self.number)
        prior = None
        if current and current["packet"]["prior"] != -1:
            packet = current["packet"]
            prior = self._prevote_record(packet["prior"], packet["proposal"])
        messages = [packet for (_, number), packet in self.own.items()
                    if number == self.number or number is None]
        if self.rules.ledger.expandable_validator_roster and self.decision is not None:
            # The verified decision already carries its proposal, phase and
            # entry proofs. Only application votes are still needed to seal.
            self._publish_frame({
                "anchor": self.rules.anchor, "timeout": [], "announcement": None, "prevote": None,
                "prior": None, "decision": self.decision,
                "messages": [packet for packet in messages if packet["kind"] == "application"],
            })
            return
        self._publish_frame({
            "anchor": self.rules.anchor,
            "timeout": self.quorum("timeout", self.number - 1) if self.number else [],
            "announcement": current, "prevote": self.latest_prevote, "prior": prior,
            "decision": self.decision, "messages": messages,
        })

    def _publish_frame(self, value):
        self.server.sealed[PROGRESS] = canonical(value, max_bytes=self.round_budget)
