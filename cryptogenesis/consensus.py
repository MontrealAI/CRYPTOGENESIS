"""Certificate rules for the fixed-leader GENESIS testnet."""

from . import codec, crypto, ledger

PROPOSAL = "consensus-proposal/v1"
VOTE = "consensus-vote/v1"
MAX_TRANSACTION_BYTES = 64 * 1024


class ConsensusError(ValueError):
    """A proposal, vote, or certificate fails the protocol rules."""


class Protocol:
    """Validate from a pinned genesis and an already authenticated parent."""

    def __init__(self, genesis):
        self.initial = ledger.genesis_state(genesis)
        self.chain = codec.digest(genesis)
        self.validators = tuple(sorted(self.initial["validators"]))
        if not 4 <= len(self.validators) <= 16:
            raise ConsensusError("GENESIS requires four to sixteen validators")

        for family in crypto.ALGORITHMS:
            keys = [self.initial["validators"][name][family] for name in self.validators]
            if len(set(keys)) != len(keys):
                raise ConsensusError("validator keys must be distinct within each family")

        self.leader = self.validators[0]
        self.quorum = (2 * len(self.validators)) // 3 + 1

    def candidate(self, height, parent, state, transaction):
        if len(codec.canonical(transaction)) > MAX_TRANSACTION_BYTES:
            raise ConsensusError("transaction exceeds size limit")

        next_state = ledger.transition(state, transaction)
        if set(next_state["validators"]) != set(self.validators):
            raise ConsensusError("validator membership is fixed in GENESIS")

        block = {
            "chain": self.chain,
            "network": state["network"],
            "height": height,
            "parent": parent,
            "epoch": state["epoch"],
            "transaction": transaction,
            "state_root": codec.digest(next_state),
        }
        return block, next_state

    def check_block(self, height, parent, state, block):
        if not isinstance(block, dict) or type(block.get("height")) is not int:
            raise ConsensusError("invalid block shape")
        if type(block.get("epoch")) is not int or "transaction" not in block:
            raise ConsensusError("invalid block shape")

        candidate, next_state = self.candidate(height, parent, state, block["transaction"])
        if candidate != block:
            raise ConsensusError("block does not match expected parent, height, epoch or state")
        return next_state

    @staticmethod
    def signing_families(state, next_state):
        # Retirement must prove an operational quorum under the prospective
        # policy. For other transitions the parent policy authorizes the block.
        return tuple(family for family in state["active"] if family in next_state["active"])

    @staticmethod
    def signing_message(domain, validator, block):
        return codec.message(
            domain,
            {
                "chain": block["chain"],
                "network": block["network"],
                "height": block["height"],
                "epoch": block["epoch"],
                "validator": validator,
                "block": codec.digest(block),
            },
        )

    def check_signature(self, domain, validator, state, next_state, block, signatures):
        if validator not in self.validators or not crypto.verify(
            state["validators"][validator],
            self.signing_message(domain, validator, block),
            signatures,
            allowed=self.signing_families(state, next_state),
        ):
            raise ConsensusError("invalid validator authorization")

    def check_proposal(self, height, parent, state, packet):
        if not isinstance(packet, dict) or set(packet) != {"block", "proposal"}:
            raise ConsensusError("invalid proposal envelope")

        block = packet["block"]
        next_state = self.check_block(height, parent, state, block)
        self.check_signature(PROPOSAL, self.leader, state, next_state, block, packet["proposal"])
        return next_state

    def validate_certificate(self, height, parent, state, certificate):
        if not isinstance(certificate, dict) or set(certificate) != {"block", "proposal", "votes"}:
            raise ConsensusError("invalid finality certificate envelope")

        votes = certificate["votes"]
        if not isinstance(votes, dict) or len(votes) != self.quorum:
            raise ConsensusError("finality certificate must contain exactly one quorum")

        block = certificate["block"]
        next_state = self.check_proposal(
            height,
            parent,
            state,
            {"block": block, "proposal": certificate["proposal"]},
        )
        for validator, signatures in votes.items():
            self.check_signature(VOTE, validator, state, next_state, block, signatures)
        return next_state
