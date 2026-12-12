"""Disposable, owner-operated TEST workbench. No network or external wallets.

Only share a copy of public/. Prepare and verify never read a signer. The local
operator reviews each role's intent before certifying against disposable keys.
This is a one-host functional exercise, without organizational independence.
"""

from argparse import ArgumentParser, SUPPRESS
from contextlib import contextmanager
import json
from pathlib import Path
import shlex

from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native, native_sdk

from . import custody, ledger, submission, wallet
from .codec import canonical, digest
from .wallet_storage import private_directory, private_lock


VALIDATORS = tuple(f"validator-{i}" for i in range(4))
GOVERNORS = tuple(f"governor-{i}" for i in range(4))
ACCOUNTS = ("sponsor", "agent", "recipient", "reviewer", "arbiter", "collector")
FUNDS = {name: 0 if name == "collector" else 10_000 for name in ACCOUNTS}
ACTIONS = {
    "pay": ("Pay", "Payer"),
    "fund": ("Fund job escrow", "Financer le travail sous séquestre"),
    "deliver": ("Submit evidence", "Remettre la preuve"),
    "review": ("Approve evidence", "Approuver la preuve"),
    "accept": ("Accept the reviewed work", "Accepter le travail vérifié"),
    "settle": ("Release escrow", "Verser les fonds sous séquestre"),
    "cancel": ("Worker cancels and refunds escrow", "Annuler et rembourser les fonds"),
    "refund": ("Refund expired escrow", "Rembourser à échéance"),
    "deploy": ("Install the payment contract", "Installer le contrat de paiement"),
    "grant": ("Allow deposits only", "Autoriser les dépôts seulement"),
    "deposit": ("Deposit under the grant", "Déposer selon le mandat"),
    "payout": ("Pay from the contract", "Payer depuis le contrat"),
    "revoke": ("Revoke the deposit grant", "Révoquer le mandat de dépôt"),
}
JOB_ACTIONS = {"fund", "deliver", "review", "accept", "settle", "cancel", "refund"}
NEXT = {"open": "deliver", "submitted": "review", "approved": "accept", "accepted": "settle"}
STATES = {
    "pending": ("Pending", "En attente"), "final": ("Final", "Définitif"),
    "refunded": ("Refunded", "Remboursé"), "failed": ("Failed", "Échec"),
}
SAMPLE = {"fund": "Add 19 and 23", "deliver": "19 + 23 = 42", "review": "Verified 42 by addition"}
SAMPLE_FR = {"fund": "Additionner 19 et 23", "deliver": "19 + 23 = 42", "review": "Somme vérifiée, résultat 42"}
FOLLOW_UP = {"fund": "deliver", "deliver": "review", "review": "accept", "accept": "settle",
             "deploy": "grant", "grant": "deposit", "deposit": "payout", "payout": "revoke"}
STEPS = ("pay", "fund", "deliver", "review", "accept", "settle", "fund", "cancel",
         "deploy", "grant", "deposit", "payout", "revoke")
MAX_STEPS = 256


def _genesis(policy):
    return ledger.make_genesis(
        {name: {"balance": amount, "policy": policy(name)} for name, amount in FUNDS.items()},
        {name: policy(name) for name in VALIDATORS}, "SOVEREIGN valueless TEST workbench v1",
        pq_only=True, validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={name: policy(name) for name in GOVERNORS},
        native_fees={"collector": "collector", "registration": 5, "transfer": 2},
        native_batch={"max_transfers": 8, "collect_ms": 0},
        native_compute={"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1},
    )


def initialize(directory):
    """Make a fresh disposable TEST history. Never import any existing wallet."""
    native.engine()  # Check the installed execution profile before writing anything.
    root, backend = Path(directory), StandardCrypto()
    root.mkdir(mode=0o700)
    private = root / "private"
    private.mkdir(mode=0o700)
    policies = {}
    for role in (*VALIDATORS, *GOVERNORS, *ACCOUNTS):
        keys = wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
        policies[role] = ledger.make_policy(keys.values())
        if role in (*VALIDATORS, "sponsor", "agent", "reviewer"):
            wallet.save_wallet(private / f"{role}.key", keys)
    genesis = _genesis(policies.__getitem__)
    wallet.write_json(private / "genesis.json", genesis)
    wallet.write_json(root / "public" / "genesis.json", genesis)
    return History(root / "public").summary()


def intent(action, *, job=None, amount=None, to=None, text=None, request_id=None, window=None):
    """Build one bounded intent. Reuse its ID on retry, choose a new ID for a new payment."""
    if action not in ACTIONS:
        raise ValueError("unknown TEST action")
    fields = {"action": action}
    if action in JOB_ACTIONS:
        fields["job"] = ledger._identifier("work" if job is None else job)
    elif job is not None:
        raise ValueError("job applies only to job actions")
    defaults = {"pay": 17, "fund": 83, "deposit": 5, "payout": 5, "grant": 5}
    if action in defaults:
        fields["amount"] = ledger._integer(defaults[action] if amount is None else amount, 1, 10_000, "amount")
    elif amount is not None:
        raise ValueError("this amount is determined by the current obligation")
    if action in {"pay", "payout"}:
        fields["to"] = "recipient" if to is None else to
        if fields["to"] not in ("recipient", "agent", "reviewer", "arbiter"):
            raise ValueError("choose recipient, agent, reviewer or arbiter")
    elif to is not None:
        raise ValueError("the beneficiary is fixed for this operation")
    if action in SAMPLE:
        content = SAMPLE[action] if text is None else text
        if type(content) is not str or not 1 <= len(content) <= 512 or not content.isprintable():
            raise ValueError("use 1 to 512 printable characters")
        fields["text"] = content.encode("utf-8").hex()
    elif text is not None:
        raise ValueError("text applies to fund, deliver and review")
    if action in {"fund", "grant"}:
        fields["window"] = ledger._integer(32 if window is None else window, 4, 256, "window")
    elif window is not None:
        raise ValueError("window applies to fund and grant")
    fields["request_id"] = ledger._identifier(
        request_id if request_id is not None else action + ("-" + fields["job"] if "job" in fields else ""))
    return fields


def _check_intent(item):
    fields = dict(item)
    if "text" in fields:
        fields["text"] = bytes.fromhex(fields["text"]).decode("utf-8")
    if canonical(intent(**fields)) != canonical(item):
        raise ValueError("noncanonical TEST intent")


def _proposal(chain, item):
    """Agent preparation and the operator UI both use native wallet admission and simulation."""
    _check_intent(item)
    action = item["action"]
    actor, receiver, amount = "sponsor", item.get("to", "contract-1"), item.get("amount", 0)
    state = chain.state
    compute = state["compute"]
    if action == "pay":
        tx = custody.prepare_request(chain, "transfer", actor, {"to": receiver, "amount": amount})["transaction"]
    else:
        op = action
        if action in JOB_ACTIONS:
            name = item["job"]
            data = {"job": name}
            receiver = "agent"
            if action == "fund":
                op = "job_commission"
                data.update(worker="agent", reviewer="reviewer", arbiter="arbiter", amount=amount,
                            spec=digest("useful-test-spec-v1", item["text"]), expires=chain.height + item["window"])
            else:
                job = compute["jobs"].get(name)
                if not job:
                    raise ValueError("fund the job first")
                amount = job["amount"]
                op = "job_" + action
                if action == "deliver":
                    actor, op = "agent", "job_submit"
                    data.update(spec=job["spec"], evidence=digest("useful-test-evidence-v1", item["text"]))
                elif action == "review":
                    actor = "reviewer"
                    data.update(spec=job["spec"], evidence=job["evidence"], approve=True,
                                verdict=digest("useful-test-verdict-v1", item["text"]))
                elif action == "accept":
                    data.update({key: job[key] for key in ("spec", "evidence", "verdict")})
                elif action in {"cancel", "refund"}:
                    actor, receiver = ("agent" if action == "cancel" else "sponsor"), "sponsor"
        elif action == "deploy":
            from sovereign_compute.native_campaign import PAYMENT
            from sovereign_compute.runtime import compile_contract
            data = {"contract": 1, "module": compile_contract(PAYMENT)}
        elif action == "revoke":
            data = {"grant": "deposit-only"}
        else:
            contract = compute["contracts"].get("1")
            if contract is None:
                raise ValueError("deploy the payment contract first")
            data = {"contract": 1, "code": contract["code"], "epoch": contract["epoch"], "dependencies": {}}
            if action == "grant":
                data.update(grant="deposit-only", agent="agent", operation=0, args=[0, 0, 0],
                            per_use=min(5, amount), limit=amount, expires=chain.height + item["window"])
            elif action == "deposit":
                op, actor = "agent_invoke", "agent"
                data.update(grant="deposit-only", value=amount, call={"operation": 0, "args": [0, 0, 0], "fuel": 100})
            else:
                op = "invoke"
                data.update(value=0, call={"operation": 1, "args": [state["accounts"][receiver]["compute_id"],
                                                                    amount, 0], "fuel": 100})
        tx = chain.transaction("compute", actor, {"action": op, "input": data}, valid_for=20)
        if native_sdk.simulate(chain, tx)["execution"]["status"] != "committed":
            raise ValueError("contract would revert")
    review = digest("useful-test-review-v1", [chain.tip, item, tx])
    preview = {"intent": item, "review": review, "amount": amount, "recipient": receiver, "authority": actor,
               "fee": tx["payload"]["fee"], "transaction": tx, "status": "pending",
               "next_after_commit": FOLLOW_UP.get(action, "verify")}
    if action in {"deposit", "revoke"}:
        grant = compute["grants"]["deposit-only"]
        preview["grant"] = {key: grant[key] for key in ("owner", "agent", "limit", "remaining", "per_use", "expires")}
        preview["grant"]["available_after"] = grant["remaining"] - amount if action == "deposit" else 0
    return preview


def _entries(directory):
    entries = sorted(directory.glob("stage-*.json"))
    if len(entries) > MAX_STEPS or any(path.name != f"stage-{i:04d}.json" for i, path in enumerate(entries, 1)):
        raise ValueError("incomplete TEST history")
    return entries


class History:
    """Independently replay public native seals. No private file or signer is needed."""

    def __init__(self, directory):
        directory = Path(directory)
        genesis = wallet.read_json(directory / "genesis.json")
        roles = {**genesis["validators"], **genesis["governors"],
                 **{name: account["policy"] for name, account in genesis["accounts"].items()}}
        if canonical(genesis) != canonical(_genesis(roles.__getitem__)):
            raise ValueError("only the exact disposable TEST profile is supported")
        self.chain = StandardNativeLedger(genesis, StandardCrypto())
        self.fees = 0
        self.results = {}
        self.pin = self.chain.chain_id
        for path in _entries(directory):
            self.append(wallet.read_json(path))

    def _preview(self, item):
        preview = _proposal(self.chain, item)
        if "job" in item:
            prior = [entry["intent"] for entry in self.results.values()]
            preview["work"] = {row["action"]: bytes.fromhex(row["text"]).decode("utf-8")
                               for row in (*prior, item) if row.get("job") == item["job"] and "text" in row}
        return preview

    def append(self, record):
        ledger._object(record, {"intent", "seal"}, "certified TEST stage")
        item, seal = record["intent"], record["seal"]
        preview = self._preview(item)
        rows = seal["native_block"]["body"]["transactions"]
        if len(rows) != 1 or canonical(rows[0]["body"]) != canonical(preview["transaction"]):
            raise ValueError("signed transaction differs from the reviewed operation")
        if item["request_id"] in self.results:
            raise ValueError("duplicate request ID")
        chain = verify_certified(self.chain, seal)
        txid = submission.transaction_id(rows[0])
        state = chain.state
        if preview["transaction"]["kind"] == "compute":
            receipt = state["compute"]["receipts"][txid]
            if receipt["status"] != "committed" or receipt["fee"] != preview["fee"]:
                raise ValueError("unexpected Compute outcome")
        self.fees += preview["fee"]
        if state["accounts"]["collector"]["balance"] != self.fees:
            raise ValueError("fee reconciliation failed")
        self.chain = chain
        self.pin = digest("useful-test-checkpoint-v1", [self.pin, preview["review"], txid, chain.tip])
        status = "refunded" if item["action"] in ("cancel", "refund") else "final"
        self.results[item["request_id"]] = {**preview, "id": txid, "pin": self.pin, "status": status,
                                            "height": chain.height, "tip": chain.tip, "chain_id": chain.chain_id}
        self.summary()  # Check spendable + escrow + contract at every certified height.

    def prepare(self, item, *, using_sample=False):
        _check_intent(item)
        old = self.results.get(item["request_id"])
        if old is not None:
            if canonical(old["intent"]) != canonical(item):
                raise ValueError("request ID already used for different terms")
            return old
        if self.chain.height >= MAX_STEPS:
            raise ValueError("TEST workbench is full")
        preview = self._preview(item)
        if using_sample and item["action"] in {"deliver", "review"} and any(
                text != SAMPLE[step] for step, text in preview["work"].items()):
            raise ValueError("supply --text for custom work / précisez --text pour ce travail")
        return preview

    def summary(self):
        state = self.chain.state
        balances = {role: record["balance"] for role, record in state["accounts"].items()}
        app = state["compute"]
        vault = sum(entry["balance"] for entry in app["contracts"].values())
        jobs = {name: {**entry, "next": ("refund" if entry["expires"] <= self.chain.height
                                         and entry["status"] in ("open", "submitted", "approved")
                                         else NEXT.get(entry["status"]))}
                for name, entry in app["jobs"].items()}
        escrow = sum(entry["escrow"] for entry in jobs.values())
        total = sum(balances.values()) + vault + escrow
        if total != sum(FUNDS.values()):
            raise ValueError("TEST conservation failed")
        return {"chain_id": self.chain.chain_id, "height": self.chain.height, "tip": self.chain.tip,
                "root": self.chain.state_commitment(), "pin": self.pin, "fees": self.fees, "balances": balances,
                "jobs": jobs, "escrow": escrow, "vault": vault, "grants": app["grants"], "total": total}


def verify(directory, pin):
    history = History(directory)
    if history.pin != pin:
        raise ValueError("history does not match the supplied independent checkpoint")
    return {**history.summary(), "verified": True, "receipts": list(history.results.values())}


def _publish(source, target):
    if target.exists():
        if canonical(wallet.read_json(target)) != canonical(wallet.read_json(source)):
            raise ValueError("public TEST history diverges from the local signed journal")
    else:
        wallet.write_json(target, wallet.read_json(source))


@contextmanager
def _owner_history(directory):
    """Reconcile interrupted public exports under the same lock used to sign."""
    root = private_directory(directory, "owner directory must be private", create=False)
    private = private_directory(root / "private", "private journal required", create=False)
    public = private_directory(root / "public", "public export directory required")
    with private_lock(private / "operator.lock"):
        history = History(private)
        _publish(private / "genesis.json", public / "genesis.json")
        for source in _entries(private):
            _publish(source, public / source.name)
        if len(_entries(public)) != history.chain.height:
            raise ValueError("public TEST history exceeds the local signed journal")
        yield history, private, public


def commit(directory, item, approved):
    """Owner-only. Journal the complete signed stage before publishing its public copy."""
    with _owner_history(directory) as (history, private, public):
        preview = history.prepare(item)
        if approved != preview["review"]:
            raise ValueError("approval is stale or does not match this operation")
        if preview["status"] != "pending":
            return preview
        chain = history.chain
        keys = {role: wallet.load_wallet(private / f"{role}.key", chain.crypto)
                for role in (*VALIDATORS, preview["authority"])}
        tx = preview["transaction"]
        envelope = ledger.envelope(tx, wallet.sign_message(chain.crypto, keys[tx["actor"]], ledger.tx_message(tx)))
        fixture = SealingFixture(chain, VALIDATORS, keys)
        fixture.include(envelope)
        record = {"intent": item, "seal": fixture.seals[0]}
        history.append(record)
        name = f"stage-{history.chain.height:04d}.json"
        wallet.write_json(private / name, record)
        _publish(private / name, public / name)
        return history.results[item["request_id"]]


def _describe(record, lang):
    fr = lang == "fr"
    item = record["intent"]
    action = item["action"]
    state = STATES[record["status"]][fr]
    operation = ACTIONS[action][fr]
    actor, recipient, amount, fee = (record[key] for key in ("authority", "recipient", "amount", "fee"))
    heading = f"{state} · {operation}"
    if "job" in item:
        heading += (" · Travail " if fr else " · Job ") + item["job"]
    details = [heading]
    if fr:
        details.append(f"Montant concerné {amount} TEST · Bénéficiaire {recipient} · "
                       f"{actor} signe et paie {fee} TEST de frais.")
    else:
        details.append(f"Amount involved {amount} TEST · Recipient {recipient} · "
                       f"{actor} signs and pays {fee} TEST in fees.")
    if action in {"deliver", "review", "accept"}:
        details.append(("Les fonds restent sous séquestre." if fr else "Funds remain in escrow."))
    if action in JOB_ACTIONS:
        for key, labels in (("fund", ("Terms", "Consigne")), ("deliver", ("Evidence", "Preuve")),
                            ("review", ("Review", "Avis"))):
            if key in record.get("work", {}):
                text = record["work"][key]
                if fr and text == SAMPLE[key]:
                    text = SAMPLE_FR[key]
                details.append(f"{labels[fr]} — {text}")
    payload = record["transaction"]["payload"].get("input", {})
    if action == "fund":
        expires = payload["expires"]
        details.append((f"agent effectue le travail · reviewer vérifie · arbiter arbitre · échéance au bloc {expires}."
                        if fr else f"Worker agent · reviewer checks · arbiter arbitrates · deadline block {expires}."))
    if action == "grant":
        limit, expires = payload["per_use"], payload["expires"]
        details.append((f"agent peut déposer jusqu’à {limit} TEST à la fois pour sponsor avant la fin du bloc "
                        f"{expires}. Le montant affiché est le plafond total. Seuls les frais sont débités maintenant."
                        if fr else f"agent may deposit up to {limit} TEST at a time from sponsor through block "
                        f"{expires}. The amount shown is the total limit. Only the fee is charged now."))
    if action == "deposit":
        remaining = record["grant"]["available_after"]
        details.append((f"sponsor finance le dépôt de {amount} TEST. agent paie les frais de {fee} TEST. "
                        f"Solde du mandat après dépôt {remaining} TEST." if fr else
                        f"sponsor funds the {amount} TEST deposit. agent pays the {fee} TEST fee. "
                        f"Grant remaining after deposit {remaining} TEST."))
    if action == "revoke":
        details.append(("agent perd le droit de déposer pour sponsor." if fr else
                        "agent loses permission to deposit for sponsor."))
    if action == "payout":
        details.append(("Seul sponsor peut verser les fonds du contrat." if fr else
                        "Only sponsor may release funds from this contract."))
    if record["status"] == "pending":
        details.append(("Vérifiez ces détails avant de signer. Refusez en cas de doute." if fr else
                        "Check these details before signing. Decline if anything is unclear."))
    else:
        details.append(("Conservez le reçu et son empreinte pour la vérification." if fr else
                        "Keep the receipt and checkpoint for verification."))
    follow_up = record["next_after_commit"]
    if follow_up in ACTIONS:
        details.append(("Prochaine étape · " if fr else "Next step · ") + ACTIONS[follow_up][fr])
    else:
        details.append("Prochaine étape · Vérifier le reçu avec verify." if fr else
                       "Next step · Check the receipt with verify.")
    return "\n".join(details)


def _present(result, lang):
    if "intent" in result:
        return {**result, "message": _describe(result, lang)}
    fr = lang == "fr"
    steps = {name: ACTIONS[entry["next"]][fr] if entry["next"] else
             STATES["refunded" if entry["status"] == "refunded" else "final"][fr]
             for name, entry in result["jobs"].items()}
    return {**result, "next": steps,
            "message": ("Historique TEST local. L’agent prépare avec la copie de public/. Le titulaire signe "
                        "dans son dossier privé. Le compte agent doit obtenir un mandat de sponsor pour déposer."
                        if fr else "Local TEST history. Agents prepare using a copy of public/. The owner signs "
                        "privately. The enrolled agent account needs a sponsor grant for deposits.")}


def _guide(lang):
    print("TEST sans valeur · Paiement et travail rémunéré · Six confirmations séparées.\n"
          "Choisissez le nom d’un nouveau dossier. Refusez pour faire une pause. "
          "Relancez la même commande pour reprendre sans double paiement.\n"
          "sovereign-useful-test walk mon-essai --through job --lang fr"
          if lang == "fr" else
          "Valueless TEST · Payment and funded Job · Six separate approvals.\n"
          "Choose a new folder name. Decline to pause. Repeat the same command to resume without paying twice.\n"
          "sovereign-useful-test walk my-trial --through job --lang en")


def _walk(root, lang, through="all"):
    fr = lang == "fr"
    if not root.exists():
        initialize(root)
    elif not (root / "private/genesis.json").is_file():
        raise ValueError("Choisissez un nouveau dossier ou le dossier du titulaire contenant private/."
                         if fr else "Choose a new folder or the owner folder containing private/.")
    with _owner_history(root) as (history, _, public):
        completed = history.chain.height
    steps = STEPS[:{"payment": 1, "job": 6, "all": len(STEPS)}[through]]
    print("TEST sans valeur · Rôles locaux simulés · Ne partagez que la copie de public/."
          if fr else "Valueless TEST · Local role rehearsal · Share only a copy of public/.")
    print("Vous autorisez chaque rôle séparément. Seul un mandat de sponsor permet au compte agent "
          "de déposer pour sponsor. Préparer ne donne aucun droit de signature."
          if fr else "You approve each role separately. The agent account needs a sponsor "
          "grant to deposit on sponsor’s behalf. Preparation gives no signing authority.")
    if completed:
        print("Reprise · Les opérations certifiées ne seront pas répétées."
              if fr else "Resuming · Certified actions will not be repeated.")
    for index, action in enumerate(steps):
        item = intent(action, job="refund" if index in (6, 7) else None)
        preview = history.prepare(item, using_sample=True)
        if preview["status"] != "pending":
            continue
        print(f"\n{index + 1}/{len(steps)}   " + _describe(preview, lang))
        try:
            reply = input("Signer pour ce rôle TEST ? [o/N] " if fr else "Sign for this TEST role? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            reply = ""
        if reply.strip().lower() not in (("o", "oui") if fr else ("y", "yes")):
            print("Pause. Pour reprendre, relancez la même commande." if fr else
                  "Paused. Repeat the same command to resume.")
            print(shlex.join(["sovereign-useful-test", "walk", str(root), "--lang", lang, "--through", through]))
            return
        receipt = commit(root, item, preview["review"])
        print(_describe(receipt, lang))
        print(f"ID {receipt['id']}\nPin {receipt['pin']}")
        history = History(public)
        if history.pin != receipt["pin"]:
            raise ValueError("public readback differs from local receipt")
    if History(public).pin != history.pin:
        raise ValueError("public readback differs from local receipt")
    summary = history.summary()
    print("Reçus vérifiés · " if fr else "Receipts checked · ", end="")
    print(("Frais · Séquestre · Contrat · Total" if fr else "Fees · Escrow · Contract · Total"),
          " · ".join(str(summary[key]) for key in ("fees", "escrow", "vault", "total")), "TEST")
    if through == "job":
        paid = summary["jobs"]["work"]
        if paid["status"] != "settled" or paid["escrow"]:
            raise ValueError("missing Job payout")
        amount, worker = paid["amount"], paid["worker"]
        print(f"Travail payé · {amount} TEST versés au compte {worker}." if fr else
              f"Job paid · {amount} TEST released to the {worker} account.")
    print(shlex.join(["sovereign-useful-test", "verify", str(public), "--lang", lang, "--pin", summary["pin"]]))


def main(argv=None):
    parser = ArgumentParser(
        description="Valueless TEST only. Start with walk NEW_DIRECTORY. No real wallets, network or funds. "
                    "TEST sans valeur. Commencez par walk NOUVEAU_DOSSIER.",
        epilog="Agent: prepare PUBLIC ACTION. Owner only: commit PRIVATE_ROOT ACTION --approve REVIEW --owner-confirm. "
               "Retry with identical arguments. Keep private/ inaccessible to agents.")
    parser.add_argument("--lang", choices=("en", "fr"), default="en")
    commands = parser.add_subparsers(dest="command")
    for command in ("walk", "init", "prepare", "commit", "status", "verify"):
        sub = commands.add_parser(command)
        sub.add_argument("directory", type=Path, metavar="PUBLIC" if command in ("prepare", "status", "verify")
                         else "PRIVATE_ROOT")
        sub.add_argument("--lang", choices=("en", "fr"), default=SUPPRESS)
        if command == "walk":
            sub.add_argument("--through", choices=("payment", "job", "all"), default="all",
                             help="Stop after payment or Job payout / Arrêter après paiement ou travail payé")
        if command in ("prepare", "commit"):
            sub.add_argument("action", choices=tuple(ACTIONS))
            sub.add_argument("--job", help="Job identifier, default work")
            sub.add_argument("--amount", type=int)
            sub.add_argument("--to", help="recipient, agent, reviewer or arbiter")
            sub.add_argument("--text", help="Public terms, evidence or verdict. Use only disposable TEST data.")
            sub.add_argument("--request-id", help="Keep this ID across retries. Change it for a new payment.")
            sub.add_argument("--window", type=int, help="Lifetime in blocks for a job or grant (4–256)")
        if command == "commit":
            sub.add_argument("--approve", required=True, help="Exact reviewed digest, never a signing credential")
            sub.add_argument("--owner-confirm", action="store_true", help="I authorize this reviewed TEST role")
        if command == "verify":
            sub.add_argument("--pin", required=True, help="Checkpoint retained independently from the public copy")
    args = parser.parse_args(argv)
    if args.command is None:
        _guide(args.lang)
        return 0
    command, root = args.command, args.directory
    try:
        if command == "walk":
            _walk(root, args.lang, args.through)
            return 0
        if command == "init":
            result = initialize(root)
        elif command == "status":
            result = History(root).summary()
        elif command == "verify":
            result = verify(root, args.pin)
        else:
            item = intent(args.action, job=args.job, amount=args.amount, to=args.to, text=args.text,
                          request_id=args.request_id, window=args.window)
            if command == "prepare":
                result = History(root).prepare(item, using_sample=args.text is None)
            else:
                if not args.owner_confirm:
                    raise ValueError("owner confirmation required / confirmation du titulaire requise")
                result = commit(root, item, args.approve)
        print(json.dumps(_present(result, args.lang), ensure_ascii=False, sort_keys=True))
        return 0
    except (OSError, ValueError, LookupError, TypeError, EOFError, ImportError) as exc:
        message = ("Échec. Vérifiez l’état et les conditions avant de réessayer avec le même identifiant."
                   if args.lang == "fr" else "Failed. Check status and terms before retrying with the same ID.")
        print(json.dumps({"status": "failed", "message": message, "reason": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
