"""Walk an enrolled Linux operator through a valueless TEST history.

Use python -IB -m cryptogenesis.useful_operator with a --no-compile installation.
Use an independently retained wheel SHA-256 and checkpoint. These commands never
start a service, restore signing authority or replace an existing key or journal.
"""

from argparse import SUPPRESS, ArgumentParser, RawDescriptionHelpFormatter
from contextlib import ExitStack, closing
from hashlib import file_digest
from itertools import chain as concatenate
from pathlib import Path
from subprocess import SubprocessError
from time import monotonic_ns, time
import json
import os
import stat
import sys

from . import dynamic_sov_roster, governance, guardian_test, history, ledger, native_federation
from . import validator_registry_governance as registry, validator_status, wallet
from .wallet_storage import private_lock, regular_fd
from qualification.component_operator import test_genesis
from qualification.consensus_scale_ramp import checkpoint
from qualification.deployment_runtime import verify_installation
from qualification.federation_history_feed import FederationHistoryFeed
from qualification.production_preparation import assemble_directory
from qualification.testnet_history_ops import checkpoint_pin
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeStore


GUIDE = {
    "verify": ("Verify the approved wheel and both signature families. Use a private folder you own (0700).",
               "Vérifiez le paquet approuvé et les deux familles de signatures dans votre dossier privé (0700)."),
    "join": ("Prepare a local identity once. Share only enrollment-public.json. Obtain a reviewed registration request.",
             "Créez une identité locale une seule fois. Partagez seulement enrollment-public.json. Demandez une inscription révisée."),
    "sync": ("Replay public proofs to a checkpoint received separately. Check the chain, tip and state root.",
             "Rejouez les preuves au point de contrôle reçu séparément. Vérifiez la chaîne, le bloc et la racine d’état."),
    "validate": ("Check certified participation. Use Guardian with an approved profile and exclusive signer for service.",
                 "Vérifiez la participation certifiée. Le service Guardian exige un profil approuvé et un signataire exclusif."),
    "recover": ("Restore a keyless observer outside the archive in a new folder. Keep the original signer and journal separate.",
                "Restaurez un observateur sans clé dans un dossier neuf hors de l’archive. Gardez le signataire et le journal à part."),
    "retire": ("Wait until on standby. Stop signing. Obtain a reviewed permanent exit, then verify the certified exit.",
               "Attendez la relève. Arrêtez de signer. Faites approuver la sortie définitive, puis vérifiez sa certification."),
    "review": ("Check the role, payee, transport and request ID separately before approving. The payee, reviewers and governors must also consent.",
               "Confirmez séparément le rôle, le bénéficiaire, le transport et la demande. Il faut aussi l’accord du bénéficiaire, des vérificateurs et des gouverneurs."),
    "assigned": ("Assigned at this checkpoint. Confirm service health and recent signatures with the independent observer.",
                 "Affectation confirmée à ce bloc. Vérifiez le service et les signatures récentes avec l’observateur indépendant."),
    "standby": ("Eligible and on standby. Stay synchronized until the next certified assignment.",
                "Admissible et en attente. Restez synchronisé jusqu’à la prochaine affectation certifiée."),
    "retired": ("Permanently retired. Keep signing stopped. Retain your payee records and the original journal.",
                "Retrait définitif. Ne signez plus. Conservez les pièces du bénéficiaire et le journal d’origine."),
    "absent": ("No certified enrollment. Check the role and approval status before creating any identity.",
               "Aucune inscription certifiée. Vérifiez le rôle et le statut de l’approbation avant de créer une identité."),
    "verified": ("Installation checked. Joining requires approval. No service was started.",
                 "Installation vérifiée. L’inscription exige une approbation. Aucun service démarré."),
    "prepared": ("Possession proof prepared. Submit only the public proof for review, then sync to a new certified checkpoint.",
                 "Preuve de possession prête. Transmettez uniquement la preuve publique pour examen, puis synchronisez le nouveau point certifié."),
    "hold": ("Keep the signer stopped. Check the approved build, checkpoint and public proof feed with the site administrator.",
             "Laissez le signataire à l’arrêt. Vérifiez la version approuvée, le point de contrôle et les preuves publiques avec l’administrateur."),
}
ACTIONS = ("verify", "join", "sync", "validate", "recover", "retire")


def verify_wheel(wheel, expected):
    """Compare every installed project file to a wheel pinned out of band."""
    if not (sys.flags.dont_write_bytecode and sys.flags.isolated):
        raise ValueError("install a fresh copy with --no-compile and run python -IB -m cryptogenesis.useful_operator")
    with os.fdopen(regular_fd(wheel), "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("select a regular file for the approved wheel")
        if file_digest(source, "sha256").hexdigest() != expected:
            raise ValueError("wheel differs from the retained SHA-256")
        source.seek(0)
        verify_installation(source, Path(__file__).resolve().parents[1])
    return expected


def _pin(record):
    ledger._object(record, label="retained checkpoint")
    return {**checkpoint_pin(record), "state_root": record["state_root"]}


def _check(chain, target):
    if checkpoint(chain) != target:
        raise ValueError("chain ID, height, tip or state root differs from the retained checkpoint")


def _observer(stage, chain, feed):
    return StandardNativeStore(stage / "native", chain.genesis, crypto=chain.crypto,
                               federation_history=feed.history if feed else None)


def _verified_feed(root, chain):
    if not native_federation.rotating(chain.genesis):
        return None
    directory = root / "verified-feed"
    if directory.is_symlink():
        raise ValueError("select a local verified-feed folder")
    feed = FederationHistoryFeed(directory, chain, receipt_budget=1024)
    feed.catch_up()
    gap = any(p.stem.isdecimal() and int(p.stem) > feed.position for p in directory.glob("*.json"))
    if feed.blocked or gap:
        raise ValueError("restore the missing or rejected verified-feed records before continuing")
    return feed


def _copy_feed(feed, stage):
    """Only copy the public causal records needed to reopen without the source archive."""
    if feed:
        geneses = (f"genesis-{slot}.json" for slot in range(feed.history.registry["domains"]))
        events = (f"{number:012d}.json" for number in range(1, feed.position + 1))
        for name in concatenate(geneses, events):
            record = wallet.read_json(feed.directory / name, max_bytes=feed.limit)
            wallet.write_json(stage / "verified-feed" / name, record, max_bytes=feed.limit)


def check_restore(stage, pin):
    """Reopen solely from the new public store and a separately retained checkpoint."""
    if wallet.read_json(stage / "checkpoint.json") != pin or not (stage / "native/ledger.sqlite3").is_file():
        raise ValueError("incomplete recovery or checkpoint mismatch")
    chain = test_genesis(wallet.read_json(stage / "genesis.json"), pin["chain_id"])
    feed = _verified_feed(stage, chain)
    with closing(_observer(stage, chain, feed)) as reopened:
        _check(reopened.ledger, pin)
        if reopened._pinned_validator is not None:
            raise ValueError("restoration must remain signer-free")
    return feed.position if feed else 0


def replay(evidence, role, terminal, *, previous=None, destination=None,
           witness_policy=None, witness_pin=None):
    """Verify before publishing. Neither keys nor a live service are needed."""
    role = ledger._identifier(role)
    if (witness_policy is None) != (witness_pin is None):
        raise ValueError("supply both the witness policy and its independently retained pin")
    anchor, keys = None, ()
    if witness_policy is None:
        for item in (terminal, previous):
            if item is not None:
                plain = ledger._object(item, label="retained TEST checkpoint")
                if plain.keys() - {"chain_id", "height", "state_root", "tip", "block_id"}:
                    raise ValueError("use a plain checkpoint or authenticate the signed bundle with the witness policy")
    else:
        anchor, keys = history.authenticate(witness_policy, witness_pin, terminal, at_unix=int(time()),
                                            previous=previous, minimum_height=1)
        history.require_dual_family_witnesses(witness_policy)
    pin = _pin(anchor or terminal)
    earlier = _pin(previous) if previous is not None else None
    if earlier is not None and earlier["height"] > pin["height"]:
        raise ValueError("the checkpoint would roll back the retained height")
    root = Path(evidence).resolve(strict=True)
    genesis = ledger._object(wallet.read_json(root / "genesis.json"), label="TEST genesis")
    chain = test_genesis(genesis, pin["chain_id"])
    if not chain.committee_test:
        raise ValueError("select an isolated managed committee TEST history")
    if keys:
        history._observes_history(keys)(chain, None)
    feed = _verified_feed(root, chain)
    if earlier is not None and not earlier["height"]:
        _check(chain, earlier)
    seals = root / "seals"
    if seals.is_symlink():
        raise ValueError("select the local public seals directory")
    read = validator_status.component_reader(seals, chain.chain_id)
    signed = handoffs = joins = exits = 0
    last = first = exit_record = None
    with ExitStack() as stack:
        if destination is not None:
            parent = guardian_test.private_directory(destination.parent)
            destination = parent / destination.name
            if (destination.is_relative_to(root) or destination.exists() or destination.is_symlink()
                    or destination.name in ("", ".", "..")):
                raise ValueError("use a fresh destination outside the archive")
            stack.enter_context(private_lock(parent / f".{destination.name}.recovery.lock"))
            if destination.exists() or destination.is_symlink():
                raise ValueError("recovery destination already exists")
            stage = stack.enter_context(assemble_directory(destination))
            writer = stack.enter_context(closing(_observer(stage, chain, feed)))
        for height in range(1, pin["height"] + 1):
            seal = read(height)
            after = verify_certified(chain, seal, witness_keys=keys)
            if earlier is not None and height == earlier["height"]:
                _check(after, earlier)
            block = seal["native_block"]
            if role in block["certificate"]:
                signed += 1
                first = first or height
                last = height
            before_rows, after_rows = chain._state[registry.FIELD], after._state[registry.FIELD]
            joins += len(after_rows.keys() - before_rows.keys())
            handoffs += chain._state["validators"].keys().isdisjoint(after._state["validators"])
            for name, row in before_rows.items():
                if not row["exited"] and after_rows[name]["exited"]:
                    exits += 1
                    if name == role:
                        payee = row["payee"]
                        prior = chain._state["accounts"][payee]["balance"]
                        final = after._state["accounts"][payee]["balance"]
                        if prior != final or name in after._state["validators"]:
                            raise ValueError("exit changed the payee balance or retained a voting seat")
                        exit_record = dict(height=height, payee=payee, before_test=prior, after_test=final,
                                           transport_commitment=row["transport"])
            if destination is not None:
                writer.commit(block)
            chain = after
        _check(chain, pin)
        state = chain._state
        status, eligible, _, _ = validator_status.checkpoint_role(state, role)
        payee = state[registry.FIELD].get(role, {}).get("payee")
        result = dict(network="TEST", checkpoint=pin, previous_checked=earlier is not None,
                      witness_anchor=anchor, live_credit=False, service_started=False,
                      role=role, roster_status=status, eligible=eligible, cosigned=signed,
                      first_cosigned_height=first, last_cosigned_height=last,
                      joins=joins, disjoint_handoffs=handoffs, exits=exits, certified_exit=exit_record,
                      payee=payee, payee_balance_test=state["accounts"][payee]["balance"] if payee else None,
                      verified_feed_records=feed.position if feed else 0, keyless_restore=destination is not None)
        if destination is not None:
            writer.close()
            wallet.write_json(stage / "checkpoint.json", pin)
            wallet.write_json(stage / "genesis.json", chain.genesis)
            _copy_feed(feed, stage)
            if check_restore(stage, pin) != result["verified_feed_records"]:
                raise ValueError("restored dependency feed is incomplete")
            result["reopened_without_source"] = True
            if destination.exists() or destination.is_symlink():
                raise ValueError("recovery destination appeared during verification")
        if anchor is not None:
            history.validate_statement(terminal["statement"], witness_policy, witness_pin,
                                       at_unix=int(time()), minimum_height=1)
    return chain, result


def review(chain, role, action, request, *, approved=None, storage=None, output=None):
    """Inspect a native registry request or provide just its detached possession proof."""
    selected = governance.inspect_request(chain, request)
    body = selected["transaction"]
    if (not chain.committee_test or action not in ("join", "retire")
            or body["kind"] != ledger.SOV_DYNAMIC_ROSTER_OPERATION):
        raise ValueError("only managed TEST registration and permanent exit requests are supported")
    change = body["payload"]["change"]
    expected = registry.REGISTER if action == "join" else registry.EXIT
    if change["kind"] != expected or change["role"] != role:
        raise ValueError("operation or role differs from the reviewed request")
    if expected == registry.REGISTER:
        payee, transport = change["payee"], change["operator_evidence"]["transport"]
    else:
        row = chain._state[registry.FIELD][role]
        payee, transport = row["payee"], row["transport"]
    details = dict(request_id=selected["request_id"], action=expected, payee=payee,
                   transport_commitment=transport, governor_quorum=selected["quorum"])
    if approved is None:
        return details
    if approved != selected["request_id"] or storage is None or output is None:
        raise ValueError("supply the independently approved request ID, local identity root and a new proof file")
    local = guardian_test.private_directory(guardian_test.private_directory(storage) / role)
    with private_lock(local / ".registry-proof.lock"):
        public = wallet.read_json(local / "enrollment-public.json")
        guardian_test.verify_identity(chain, public)
        if public["role"] != role or public["policy"] != change["signing_policy"]:
            raise ValueError("local enrollment differs from the requested role or policy")
        pair = wallet.load_wallet(local / "wallet-1.json", chain.crypto)
        if ledger.make_policy(pair.values()) != public["policy"]:
            raise ValueError("local wallet differs from the reviewed enrollment")
        message = dynamic_sov_roster.message(chain, body, "possession")
        proof = wallet.sign_message(chain.crypto, pair, message)
        chain._authorize(public["policy"], proof, message, chain._state["retired_families"], all_keys=True)
        wallet.write_json(output, {"request_id": approved, "parent": chain.tip, "possession": proof})
    return details


def _command(args):
    out = dict(network="TEST", action=args.action, service_started=False, live_credit=False)
    writes_identity = args.action == "join" and not args.request
    if args.action == "verify" or writes_identity or args.approve is not None:
        if args.wheel is None or args.wheel_sha256 is None or args.storage is None:
            raise ValueError("provide --wheel, --wheel-sha256 and --storage for local key operations")
        out["wheel_sha256"] = verify_wheel(args.wheel, args.wheel_sha256)
        out["readiness"] = guardian_test.host_readiness(args.storage)
        out["algorithms"] = sorted(ledger.PQ_ONLY_ALGORITHMS)
        if args.action == "verify":
            return out, "verified"
    if args.approve is not None and (args.request is None or args.proof is None):
        raise ValueError("--approve requires --request and --proof")
    if args.proof is not None and args.approve is None:
        raise ValueError("review the request before writing any possession proof")
    read = wallet.read_json
    chain, result = replay(args.evidence, args.role, read(args.checkpoint),
                           previous=read(args.previous) if args.previous else None,
                           destination=args.destination,
                           witness_policy=read(args.witness_policy) if args.witness_policy else None,
                           witness_pin=args.witness_pin)
    out.update(result)
    if args.request is not None:
        out["review"] = review(chain, args.role, args.action, read(args.request), approved=args.approve,
                               storage=args.storage, output=args.proof)
        return out, "prepared" if args.approve else "review"
    if writes_identity:
        if (args.storage / args.role).resolve().is_relative_to(args.evidence.resolve()):
            raise ValueError("keep local signing material outside the public archive")
        guardian_test.create_verified_identity(chain, args.role, args.storage)
        out["public_registration"] = f"{args.role}/enrollment-public.json"
        return out, "join"
    if args.action == "retire" and result["certified_exit"] is None:
        raise ValueError("no certified exit for this role. Obtain a reviewed --request while on standby")
    if args.action == "validate" and (not result["cosigned"] or not result["eligible"]):
        raise ValueError("no eligible signer with a certified signature at or before this checkpoint")
    return out, result["roster_status"]


def _steps(lang, action):
    """Print the flags needed at each handoff, without handling any secret."""
    fr = lang == "fr"
    common = ("--evidence ARCHIVE --role ROLE --checkpoint POINT" if fr else
              "--evidence ARCHIVE --role ROLE --checkpoint CHECKPOINT")
    build = ("--wheel PAQUET --wheel-sha256 SHA256 --storage DOSSIER_PRIVE" if fr else
             "--wheel WHEEL --wheel-sha256 SHA256 --storage PRIVATE_DIR")
    fields = [] if action == "verify" else [common]
    if action in ("verify", "join"):
        fields.append(build)
    if action == "recover":
        fields.append("--destination NOUVEAU_DOSSIER" if fr else "--destination NEW_DIR")
    return " ".join(["sovereign-test-operator", action, "--human", "--lang", lang, *fields])


def _guide(lang):
    fr = lang == "fr"
    print("Vérifications automatiques. Inscription, service et sortie exigent une approbation. "
          "Aucun service ne démarre ici. Remplacez les mots en majuscules par vos valeurs."
          if fr else "Automatic checks only. Enrollment, service and exit require approval. "
          "No service starts here. Replace the uppercase placeholders with your values.")
    print("Installez avec --no-compile dans un environnement neuf. Utilisez un SHA-256 reçu séparément."
          if fr else "Install with --no-compile in a new environment. Use a SHA-256 received separately.")
    for step, name in enumerate(ACTIONS, 1):
        print(f"{step}. {GUIDE[name][fr]}\n   {_steps(lang, name)}")
    print("Pour chaque point signé, ajoutez --witness-policy POLITIQUE --witness-pin EMPREINTE. "
          "Utilisez --previous POINT_ANTÉRIEUR pour vérifier la continuité. "
          "Pour examiner une demande, ajoutez --request DEMANDE à join ou retire."
          if fr else "For each signed checkpoint add --witness-policy POLICY --witness-pin PIN. "
          "Use --previous PRIOR_CHECKPOINT to check continuity. "
          "To inspect a request add --request REQUEST to join or retire.")


def main(argv=None):
    parser = ArgumentParser(description=__doc__, formatter_class=RawDescriptionHelpFormatter)
    parser.add_argument("--lang", choices=("en", "fr"), default="en")
    parser.add_argument("--human", action="store_true", help="show operator instructions instead of JSON")
    sub = parser.add_subparsers(dest="action", required=False)
    for name in ACTIONS:
        command = sub.add_parser(name, help=GUIDE[name][0], description=GUIDE[name][0],
                                 formatter_class=RawDescriptionHelpFormatter, epilog=(
            "Install a clean copy with --no-compile. Start in isolated mode to preserve the verified file list.\n"
            "python -IB -m cryptogenesis.useful_operator verify --wheel FILE --wheel-sha256 DIGEST --storage PRIVATE_DIR"
            if name in ("verify", "join", "retire") else None))
        command.add_argument("--lang", choices=("en", "fr"), default=SUPPRESS)
        command.add_argument("--human", action="store_true", default=SUPPRESS)
        if name in ("verify", "join", "retire"):
            command.add_argument("--wheel", type=Path, help="approved TEST wheel for verification or local signing")
            command.add_argument("--wheel-sha256", help="trusted independent wheel digest")
            command.add_argument("--storage", type=Path, help="private directory containing role folders")
        if name != "verify":
            command.add_argument("--evidence", type=Path, required=True, help="public genesis, seals and any verified-feed")
            command.add_argument("--role", required=True)
            command.add_argument("--checkpoint", type=Path, required=True, help="retained checkpoint or signed bundle")
            command.add_argument("--previous", type=Path, help="earlier checkpoint or prior witness anchor")
            command.add_argument("--witness-policy", type=Path, help="required with a signed checkpoint bundle")
            command.add_argument("--witness-pin", help="trusted witness policy commitment")
        if name in ("join", "retire"):
            command.add_argument("--request", type=Path, help="preview a reviewed registry request before giving consent")
            command.add_argument("--approve", help="exact request ID to authorize ONLY local proof of possession")
            command.add_argument("--proof", type=Path, help="new public possession proof file")
        if name == "recover":
            command.add_argument("--destination", type=Path, required=True, help="new directory in a private parent")
    parser.set_defaults(request=None, approve=None, proof=None, destination=None)
    args = parser.parse_args(argv)
    language = int(args.lang == "fr")
    if args.action is None:
        _guide(args.lang)
        return 0
    started = monotonic_ns()
    try:
        out, next_step = _command(args)
    except (*validator_status.EVIDENCE_ERRORS, SubprocessError, IndexError) as error:
        recovery = GUIDE["hold"][language]
        if "private local directory" in str(error) or (
                isinstance(error, FileNotFoundError) and args.action == "verify" and args.storage is not None
                and error.filename == str(args.storage)):
            recovery = ("Use a new folder owned only by you. Run mkdir -m 700 PRIVATE_DIR, then repeat verify.",
                        "Créez un dossier privé avec mkdir -m 700 DOSSIER_PRIVE, puis relancez verify.")[language]
        elif args.action == "verify" or "wheel" in str(error):
            recovery = ("Check the independent SHA-256. Use a clean --no-compile installation.",
                        "Vérifiez le SHA-256 indépendant. Utilisez une installation neuve avec --no-compile.")[language]
            recovery += " " + _steps(args.lang, "verify")
        if args.human:
            print(f"HOLD · {error}\n{GUIDE[args.action][language]}\n{recovery}", file=sys.stderr)
            return 2
        print(json.dumps(dict(result="HOLD", action=args.action, detail=str(error),
                              next_action=GUIDE[args.action][language], recovery=recovery),
                         ensure_ascii=False), file=sys.stderr)
        return 2
    out.update(result="VERIFIED" if next_step not in ("review", "join", "prepared") else "PENDING",
               next_action=GUIDE[next_step][language], elapsed_ms=(monotonic_ns() - started) // 1_000_000)
    if args.human:
        status = out.get("roster_status")
        result = out["result"]
        if language:
            result = {"PENDING": "EN ATTENTE", "VERIFIED": "VÉRIFIÉ"}[result]
        print(f"TEST · {args.action} · {result}")
        if status is not None:
            print(f"{out['role']} · h{out['checkpoint']['height']} · {GUIDE[status][language]}")
            print(("Certificates signed", "Certificats signés")[language], out["cosigned"])
            if out["payee"]:
                print(f"{out['payee']} · {out['payee_balance_test']} TEST")
            if out["keyless_restore"]:
                print(("Keyless observer restored and reopened.",
                       "Observateur sans clé restauré et rouvert.")[language])
        if "review" in out:
            print(json.dumps(out["review"], ensure_ascii=False, indent=2))
        if "public_registration" in out:
            print(out["public_registration"])
        if next_step != status:
            print(out["next_action"])
        if args.action == "verify":
            print(_steps(args.lang, "join"))
        elif next_step == "review":
            print("Avec approbation indépendante uniquement, ajoutez les options suivantes." if language else
                  "Only after independent approval, add the following options.")
            print("--approve ID --proof " + ("NOUVEAU_FICHIER " if language else "NEW_FILE ") +
                  _steps(args.lang, "verify").split(args.lang+" ", 1)[1])
        elif next_step in ("join", "prepared"):
            print(_steps(args.lang, "sync"))
    else:
        print(json.dumps(out, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
