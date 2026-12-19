"""Only the primitive provider changes. Keep the native ledger, seals and message encodings."""
import base64, json, sys
from pathlib import Path
from types import SimpleNamespace
from cryptogenesis import ledger, wallet, crypto
from cryptogenesis.submission import transaction_id
from cryptogenesis.codec import canonical, loads
from qualification.unified_rules import StandardNativeLedger, StandardNativeStore
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.live_admission import LiveNode, TransferQueue
from qualification.sustained_peer import PROGRESS

PREFIX = {
    "ml-dsa-65": bytes.fromhex("308207b2300b0609608648016503040312038207a100"),
    "slh-dsa-sha2-128f": bytes.fromhex("3030300b0609608648016503040315032100"),
}
def b64(value):
    return base64.b64encode(value).decode("ascii")

class Provider:
    def generate(self, openssl_name, controls):
        name = openssl_name.lower()
        if name not in PREFIX or controls:
            raise crypto.CryptoError("Unsupported TEST suite")
        return (name + ":" + pq.create(name)).encode()

    def public_bytes(self, handle):
        name, key = handle.decode().split(":")
        return PREFIX[name] + base64.b64decode(pq.pub(key))

    def check_public(self, der):
        # Native _validate_spki already checked the OID and bit string.
        for suite, prefix in PREFIX.items():
            if der.startswith(prefix) and len(der) == len(prefix) + crypto.ALGORITHMS[suite].public_bytes:
                return
        raise crypto.CryptoError("Invalid PQ public key")

class BrowserCrypto(StandardCrypto):
    def __init__(self):
        self.memory = self._signer = Provider()

    def _memory_signature(self, algorithm, material, message, signature=None):
        ctx = crypto.SIGNATURE_CONTEXT
        if signature is not None:
            return pq.verify(algorithm.name, b64(material[-algorithm.public_bytes:]),
                             b64(message), b64(signature), ctx)
        name, key = material.decode().split(":")
        if name != algorithm.name:
            raise crypto.CryptoError("Key suite mismatch")
        return base64.b64decode(pq.sign(name, key, b64(message), ctx))

if sys.platform == "emscripten":
    from js import pq
    c = BrowserCrypto()
else:
    c = StandardCrypto()

from cryptogenesis import history, history_renewal, submission, browser_access, certified_time
from copy import deepcopy
import time, hashlib

def archive(raw):
    value = loads(raw, max_bytes=16*1024*1024)
    return value.get("history",value)

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def refused(call):
    try:
        call()
    except ValueError as error:
        return [type(error).__name__, str(error)]
    raise AssertionError("Invalid evidence accepted")

def refuse_cases(current, seal, advanced, data, checkpoint):
    def altered(path, fn):
        other = deepcopy(seal)
        node = other
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = fn(node[path[-1]])
        return refused(lambda:verify_certified(current,other))

    few = lambda x:dict(list(x.items())[:2])
    cases = dict(
        stale=refused(lambda:verify_certified(advanced,seal)),
        conflict=altered(["anchor","parent"], lambda _:advanced.tip),
        proposal=altered(["proposal","proposal"], lambda _:current.state_commitment()),
        prevotes=altered(["prevotes","signatures"],few),
        precommits=altered(["precommits","signatures"],few),
        application=altered(["native_block","certificate"],few),
        state=altered(["native_block","body","state_root"],lambda _:current.state_commitment()),
        duplicate=refused(lambda:certified_time.preview_at_head(advanced,seal["native_block"]["body"]["transactions"])))
    voter = next(iter(seal["native_block"]["certificate"]))
    for name in PREFIX:
        cases[name] = altered(["native_block","certificate",voter,name],
            lambda s: ("A" if s[0]!="A" else "B")+s[1:])
    statement = checkpoint["statement"]
    cases["expired"] = refused(lambda:history.authenticate(data["policy"], data["pin"],
        checkpoint, at_unix=statement["valid_until"]+1, backend=c))
    cases["witness"] = refused(lambda:history.authenticate(data["policy"], data["pin"],
        dict(checkpoint,approvals=dict(list(checkpoint["approvals"].items())[:1])),
        at_unix=statement["issued_at"], backend=c))
    return cases

def replay(data, tests=True, *, recover=False):
    """Historical replay at issuance. Caller must independently authenticate all pins for live use."""
    current = StandardNativeLedger(data["genesis"], c)
    if not browser_access.test_network(current) or current.chain_id != data["chain"]:
        raise ValueError("Wrong TEST chain")
    history.require_dual_family_witnesses(data["policy"])
    rows, seen, previous, negatives = [], set(), None, {}
    if not data["seals"]:
        raise ValueError("Missing history")
    for seal, cp in zip(data["seals"], data["checkpoints"], strict=True):
        block = seal["native_block"]
        when = cp["statement"]["issued_at"]
        anchor, keys = history.authenticate(data["policy"], data["pin"], cp, at_unix=when,
            minimum_height=current.height+1, previous=previous, backend=c)
        if previous is None:
            history._observes_history(keys)(current,None)
        advanced = verify_certified(current, seal, witness_keys=keys)
        history._observes_history(keys,anchor)(advanced, block)
        receipt = current.fork().commit(block)
        if (advanced.state_commitment() != receipt["state_root"] or
                advanced.height != anchor["height"] or advanced.tip != anchor["block_id"]):
            raise ValueError("Execution and checkpoint disagree")
        if tests and not rows:
            negatives = refuse_cases(current,seal,advanced,data,cp)
        if tests and len(rows)==1:
            old = data["checkpoints"][0]
            negatives["rollback"] = refused(lambda:history.authenticate(data["policy"],data["pin"],
                old,at_unix=when,previous=anchor,backend=c))
        accounts = advanced.state["accounts"]
        ids = [transaction_id(i) for i in block["body"]["transactions"]]
        if set(ids)&seen or len(set(ids))!=len(ids):
            raise ValueError("Repeated transaction")
        seen.update(ids)
        settlements = []
        for txid in ids:
            packet = submission.browser_settlement(advanced, cp, lambda h:block["body"],txid,
                advanced.height, at_unix=when)
            settlements.append(digest(dict(packet=packet,certificate=block["certificate"])))
        if "receipts" in data:
            if (len(data["receipts"])!=len(data["seals"]) or
                    [digest(r) for r in data["receipts"][len(rows)]]!=settlements):
                raise ValueError("Receipt differs from the native settlement proof")
        rows.append(dict(receipt=receipt, accounts={n:[a["balance"],a["nonce"]] for n,a in accounts.items()},
                         ids=ids, settlements=settlements, epoch=advanced.state["epoch"],
                         fees=accounts["fees"]["balance"]-current.state["accounts"]["fees"]["balance"],
                         validators=sorted(advanced.state["validators"]), certificate=sorted(block["certificate"]),
                         governance_nonce=advanced.state["governance_nonce"], seal=digest(seal)))
        current, previous = advanced, anchor
    if recover:
        return current, previous, rows
    return dict(chain=current.chain_id, rows=rows, refusals=negatives, tip=current.tip)

# Each worker has one private MEMFS and holds a Web Lock while signing.
# Enforce non-blocking exclusive opens inside that FS, including reopen.
if sys.platform == "emscripten":
    import os, weakref
    class Exclusive:
        LOCK_EX, LOCK_NB = 2, 4
        held = weakref.WeakValueDictionary()
        @classmethod
        def flock(cls, file, mode):
            if mode != cls.LOCK_EX | cls.LOCK_NB:
                raise ValueError("Unsupported file lock")
            inode = os.fstat(file.fileno()).st_ino
            if inode in cls.held and not cls.held[inode].closed:
                raise BlockingIOError("Signing store already open")
            cls.held[inode] = file
    sys.modules["fcntl"] = Exclusive

SEATS = ["seat-" + x for x in "abcd"]
GOV = ["gov-" + str(i) for i in range(4)]
FUNDS = dict(alice=100, bob=100, fees=0, sponsor=9799, recipient=1)
def fresh():
    return wallet.new_keys(c, ledger.PQ_ONLY_ALGORITHMS)

def policy(keys):
    return ledger.make_policy(keys.values())

class LabWallet:
    """Disposable test accounts. Governance here is a local fixture, never independent."""
    def __init__(self, members):
        self.keys = {n:fresh() for n in [*GOV, *FUNDS]}
        self.genesis = ledger.make_genesis(
            {n:dict(balance=b, policy=policy(self.keys[n])) for n,b in FUNDS.items()},
            {n:members[n] for n in SEATS}, name="JOIN native browser isolated TEST",
            pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
            governors={n:policy(self.keys[n]) for n in GOV},
            native_asset=dict(symbol="TEST", decimals=0),
            native_fees=dict(collector="fees", transfer=9, registration=14))
        self.current = StandardNativeLedger(self.genesis, c)
        self.wp, self.wk = history_renewal._fixture_policy(self.current.chain_id,1,ledger.PQ_ONLY_ALGORITHMS,c)

    def profile(self):
        return dict(chain=self.current.chain_id, genesis=self.genesis, policy=self.wp,
                    pin=history.policy_digest(self.wp), seals=[], checkpoints=[])

    def pay(self, actor, to, amount):
        tx = self.current.transaction("transfer", actor, dict(to=to,amount=amount))
        return ledger.envelope(tx, wallet.sign_message(c, self.keys[actor], ledger.tx_message(tx)))

    def sponsor(self, public):
        return self.current.transaction("sponsor_account", "sponsor",
            dict(account="visitor", policy=public, amount=100))

    def enroll(self, tx, proof):
        if self.sponsor(tx["payload"]["policy"]) != tx:
            raise ValueError("Incorrect sponsored account")
        return ledger.envelope(tx, wallet.sign_message(c,self.keys["sponsor"],ledger.tx_message(tx)),proof=proof)

    def motion(self, incoming, outgoing, public):
        return self.current.transaction("replace_validator","governance",
            dict(incoming=incoming, outgoing=outgoing, policy=public))

    def approve(self, tx, proof):
        return ledger.envelope(tx, proof=proof, approvals={
            n:wallet.sign_message(c,self.keys[n],ledger.tx_message(tx)) for n in GOV[:3]})

    def advance(self, seal):
        self.current = verify_certified(self.current, seal)
        now = int(time.time())
        statement = dict(schema=history.STATEMENT,chain_id=self.current.chain_id,
            policy_digest=history.policy_digest(self.wp), policy_version=1,
            height=self.current.height,block_id=self.current.tip,state_root=self.current.state_commitment(),
            issued_at=now,valid_until=now+self.wp["maximum_age_seconds"])
        return history.assemble([history._sign(n,self.wk[n],statement,self.wp,c)
                                 for n in list(self.wk)[:self.wp["witness_threshold"]]])

class Seat:
    sustained = governed = True
    outages = frozenset()
    validate_intent = None
    _install_local = LiveNode._install_local

    def __init__(self, name):
        self.identity = name
        self.path_base = Path(name)
        self.path_base.mkdir(mode=0o700)
        self.keys = fresh()
        self.server = SimpleNamespace(sealed={})
        self.db = self.store = self.seal = None

    def snapshot(self):
        result = bytearray()
        for f in sorted(self.path_base.rglob("*")):
            if not f.is_file() or not (".db" in f.name or ".sqlite3" in f.name):
                continue
            data = f.read_bytes()
            result.extend(str(f).encode()+b"\x00"+len(data).to_bytes(8,"big")+data)
        return bytes(result)

    def prove(self, tx):
        if tx["payload"]["incoming"] != self.identity or tx["payload"]["policy"] != policy(self.keys):
            raise ValueError("Incorrect replacement")
        return wallet.sign_message(c, self.keys, ledger.proof_message(tx))

    def bind(self, history):
        if self.store is not None:
            raise ValueError("Already bound")
        self.genesis = history["genesis"]
        chain = StandardNativeLedger(self.genesis,c)
        if self.identity not in self.genesis["validators"]:
            blocks = []
            for seal in history["seals"]:
                chain = verify_certified(chain, seal)
                blocks.append(seal["native_block"])
            obs = StandardNativeStore(self.path_base/"local", self.genesis, crypto=c)
            obs.install_member(self.identity, None, chain.tip, self.keys, blocks=blocks)
            obs.close()
        self._open()
        return self.ledger.chain_id

    def _resolve(self, active, retired):
        if policy(self.keys) != active:
            raise ValueError("Key policy mismatch")
        return self.keys

    def _open(self):
        self.store = StandardNativeStore(self.path_base/"local", self.genesis, crypto=c,
            validator=self.identity, wallet_resolver=self._resolve)
        self.queue = TransferQueue(self.path_base/"pending.db", self.ledger, governed=True)

    @property
    def ledger(self):
        return self.store.ledger

    def start(self, item):
        if self.db is not None:
            raise ValueError("Already active")
        self.seal = None
        result = self.queue.admit(self.ledger, item)
        self.path = self.path_base/Path("round-%d.db" % (self.ledger.height+1))
        LiveNode._start_round(self, self.path)
        return result

    def reopen(self):
        old = self.ledger.tip
        votes = deepcopy(self.peer.own)
        for f in [self.path_base/"local"/"ledger.sqlite3",self.path,self.path_base/"pending.db"]:
            if not f.is_file() or not f.stat().st_size:
                raise ValueError("Signing journal missing")
        self.db.close()
        self.store.close()
        self.queue.close()
        self._open()
        if old != self.ledger.tip:
            raise ValueError("Reopen disagreement")
        LiveNode._start_round(self, self.path)
        if votes != self.peer.own:
            raise ValueError("Signing journal differs")
        return len(self.peer.own)

    def retry(self, item):
        return self.queue.admit(self.ledger, item)

    def step(self, frames):
        for frame in frames:
            self.peer.receive_progress(loads(frame.encode(),max_bytes=self.ledger.round_envelope_budget))
        self.peer.consensus()
        self.peer.apply()
        self.peer.publish()
        return dict(frame=self.server.sealed[PROGRESS].decode(), seal=self.seal, round=self.peer.number,
                    own=[k for k,n in self.peer.own], decided=self.peer.decision is not None)

    def _install(self, seal, source):
        advanced = verify_certified(self.ledger, seal)
        receipt = self.store.commit(seal["native_block"])
        if advanced.tip != self.ledger.tip or receipt["state_root"] != advanced.state_commitment():
            raise ValueError("Execution differs from certified history")
        self.seal = seal
        self.queue.prune(self.ledger)

    def catchup(self, seal):
        if self.db is not None:
            raise ValueError("Active round")
        self._install(seal, "resync")
        return self.ledger.tip

    def finish(self, seal):
        if not self.seal:
            self._install(seal, "peer")
        elif ledger.block_id(seal["native_block"]["body"]) != self.ledger.tip:
            raise ValueError("Conflicting decision")
        self.db.close()
        self.db = None
        return self.ledger.tip

class Reader:
    def __init__(self, data, pins):
        if data["chain"] != pins["chain"] or data["pin"] != pins["pin"]:
            raise ValueError("Unexpected chain or witness authority")
        self.current, self.anchor, self.rows = replay(data, False, recover=True)
        self.wp, self.pin = data["policy"], pins["pin"]
        if (self.anchor["height"] != pins["height"] or self.current.tip != pins["tip"]
                or digest(data["checkpoints"][-1]) != pins["head"]):
            raise ValueError("Wrong checkpoint or rollback")
        self.last = data["checkpoints"][-1]
        self.keys = None

    def _fresh(self):
        history.authenticate(self.wp,self.pin,self.last,at_unix=int(time.time()),
                             previous=self.anchor,backend=c)

    def create(self):
        self._fresh()
        if self.keys is not None or "visitor" in self.current.state["accounts"]:
            raise ValueError("Unavailable disposable wallet")
        self.keys = fresh()
        return policy(self.keys)

    def consent(self, tx):
        self._fresh()
        expected = self.current.transaction("sponsor_account","sponsor",
            dict(account="visitor",policy=policy(self.keys),amount=100))
        if tx != expected:
            raise ValueError("Wrong registration")
        return wallet.sign_message(c,self.keys,ledger.proof_message(tx))

    def send(self,to="recipient",amount=7):
        self._fresh()
        tx = self.current.transaction("transfer",getattr(self,"owner","visitor"),dict(to=to,amount=amount))
        if hasattr(self, "payment"):
            if self.payment["body"] != tx:
                raise ValueError("Payment already requested in this session")
            return self.payment
        item = ledger.envelope(tx,wallet.sign_message(c,self.keys,ledger.tx_message(tx)))
        certified_time.preview_at_head(self.current,[item])
        self.payment = item
        return item

    def terms(self):
        self._fresh()
        return dict(fee=self.current.genesis["native_fees"]["transfer"],
            recipients=[n for n in ("recipient","alice","bob") if n in self.current.state["accounts"]])

    def identify(self, item):
        if item != getattr(self,"payment",None):
            raise ValueError("Not the selected payment")
        return transaction_id(item)


    def include(self, seal, cp, requested):
        anchor, keys = history.authenticate(self.wp,self.pin,cp,at_unix=int(time.time()),
            minimum_height=self.current.height+1,previous=self.anchor,backend=c)
        advanced = verify_certified(self.current,seal,witness_keys=keys)
        block = seal["native_block"]
        if advanced.height != anchor["height"]:
            raise ValueError("Wrong checkpoint height")
        history._observes_history(keys,anchor)(advanced,block)
        packet = submission.browser_settlement(advanced,cp,lambda h:block["body"],
            transaction_id(requested),advanced.height)
        self.current,self.last,self.anchor = advanced,cp,anchor
        return dict(id=transaction_id(requested),height=advanced.height,tip=advanced.tip,balance=advanced.state["accounts"]["visitor"]["balance"],
                    settlement=digest(dict(packet=packet,certificate=block["certificate"])))

def decode_parts(parts):
    data = loads(parts["profile"])
    data["seals"] = [loads(s) for s in parts["seals"]]
    data["checkpoints"] = [loads(s) for s in parts["checkpoints"]]
    if "receipts" in parts:
        data["receipts"] = [loads(s) for s in parts["receipts"]]
    return data

def payment_receipt(parts,pins,txid):
    # Authenticate the initial trust point separately from the untrusted link.
    data = decode_parts(parts)
    if data["chain"] != pins["chain"] or data["pin"] != pins["pin"]:
        raise ValueError("Uncommissioned chain or authority")
    h = pins["height"]
    if not 1 <= h <= len(data["seals"]) or digest(data["checkpoints"][h-1]) != pins["head"]:
        raise ValueError("Wrong checkpoint or incomplete history")
    rows = replay(data,False)["rows"]
    if rows[h-1]["receipt"]["block_hash"] != pins["tip"]:
        raise ValueError("Conflicting parent")
    for index in range(len(rows)):
        row = rows[index]
        if txid not in row["ids"]:
            continue
        pos = row["ids"].index(txid)
        tx = data["seals"][index]["native_block"]["body"]["transactions"][pos]["body"]
        if tx["kind"] != "transfer":
            raise ValueError("This transaction is not a payment")
        return dict(id=txid, height=index+1,tip=row["receipt"]["block_hash"],
            settlement=row["settlements"][pos], amount=tx["payload"]["amount"],
            to=tx["payload"]["to"], sender=tx["actor"], fee=tx["payload"]["fee"],
            signed=len(row["certificate"]))
    raise ValueError("Payment not certified in this history")

actor = None
def command(op, *args):
    global actor
    if op == "receipt" and actor is None:
        return payment_receipt(*args)
    if op == "inspect":
        return replay(archive(args[0]),False)
    if op == "replay":
        return replay(*args)
    if op == "recover" and actor is None:
        parts,pins = args
        data = decode_parts(parts)
        actor = Reader(data,pins)
        return actor.rows
    if op == "seat" and actor is None and args[0] in [*SEATS,"seat-e"]:
        actor = Seat(*args)
        return policy(actor.keys)
    if op == "genesis" and actor is None:
        actor = LabWallet(*args)
        return actor.profile()
    if op in ("pay","create","consent","terms","send","identify","include","sponsor","enroll","motion","approve","advance","prove","bind","start","step","finish","catchup","reopen","retry"):
        return getattr(actor, op)(*args)
    raise ValueError("Unavailable role operation")
