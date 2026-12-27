"""Bridge Owner.sponsor to the measured Ubuntu sponsor journal.

No vault, network, keystore or unlock interface. Use a clean isolated native
process and the existing enrolled sponsor binding inside local custody only.
"""
from pathlib import Path
import sys

from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from owner.owner_session import deps, DEPS
from owner_local_h4 import read, decode, private
from fresh_h45_receipts import need, digest
from fresh_h45_owner import Owner


def measured(directory):
    root=private(directory)
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    need({f.name for f in root.iterdir()}==set(DEPS))
    names={Path(file).stem for file in DEPS}
    need(not names.intersection(sys.modules))
    bindings=deps(root)
    for name in names:
        module=sys.modules[name]
        need(Path(module.__file__).resolve(strict=True)==root/(name+".py"))
    return bindings


def held_journal(owner, directory, bindings, signer):
    """Use a persistent owner directory. Never recycle or clear a prior claim."""
    need(isinstance(owner,Owner))
    root=private(directory)
    _,package,hold,handoff=bindings
    from operator_grant_courier import make_request
    run=owner.run
    owner.window()
    def exact_scope():
        owner.window()
        need(owner.run==run and owner.phase=="hold"
             and digest(owner.bank)==owner.plan["sponsor_scope"])
        return owner.floor
    def sign(message):
        exact_scope()
        return signer(message)
    def once(bank,request):
        need(canonical(bank)==canonical(owner.bank) and digest(request)==owner.grant_id)
        exact_scope()
        stage=root/run
        stage.mkdir(mode=0o700)
        wallet.sync_directory(root)
        session=handoff(root/"sponsor-journal",scope=bank,
            expected_scope_sha256=owner.plan["sponsor_scope"],verified_view=exact_scope,
            tip_at=lambda height:exact_scope().tip if height==3 else None,
            enqueue_once=hold,verify_receipt=lambda _:None,sign_sponsor=sign)
        data=make_request(bank,request["body"],request["proof"])
        incoming=stage/"request.json"
        outgoing=stage/"held.json"
        wallet.write_json(incoming,data,max_bytes=262144)
        result=package(session,incoming,data["request_id"],outgoing)
        exact_scope()
        response=decode(read(outgoing,262144),262144)
        need(response["request_id"]==data["request_id"]
             and result["id"]==response["txid"]==transaction_id(response["envelope"]))
        return response["envelope"]
    return once
