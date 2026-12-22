"""Payment-only H3 -> H4 coordination; no network, keys, faucet, or AWS code.

The authorized field entrypoint must supply authenticated read-only seat handles,
an exact single-origin payment courier and independently verified operating
authority. These callbacks are not themselves a deployment or authorization.
"""
from hashlib import sha256
from cryptogenesis import history
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from guarded_h2_round import ensure


def finish_current_payment(guarded, funded, roster, renewed, *,
                           tip_pin, retained_pin, backend, verify_window,
                           ready_for_safari, receive_payment_once, witness_h4_once):
    """Resume the one certified H3 floor, then qualify exactly one received payment.

    `funded` is returned by the pinned keyless H3 reader. `verify_window` must
    authenticate actual provider/operator/witness permissions at the caller's
    boundary, not merely read boolean flags from the request. No callbacks may
    accept a second grant, request, payment delivery or witness request.
    """
    parent=funded["head"];profile=funded["profile"];retained=funded["retained"]
    policy=profile["policy"];pin=profile["pin"];visitor=funded["grant_account"]
    ensure(funded["proposal"]=={"amount":7,"fee":9,"recipient":"alice","spend_nonce":0},
           "unexpected payment scope")
    verify_window()
    restored=guarded.restore_h3_payment_floor(parent,roster,retained,renewed,
            tip_pin=tip_pin,retained_pin=retained_pin,witness_policy=policy,
            witness_pin=pin,backend=backend)
    parent_anchor,keys=history.authenticate(policy,pin,renewed,at_unix=int(guarded.clock()),
            minimum_height=3,previous=funded["anchor"],backend=backend)
    ensure(parent_anchor["block_id"]==tip_pin and parent_anchor["state_root"]==parent.state_commitment(),
           "renewed stock H3 checkpoint differs from restored seats")
    history._observes_history(keys,parent_anchor)(parent,funded["seal"]["native_block"])
    verify_window()
    ready_for_safari(restored,funded["proposal"])
    wire=receive_payment_once()
    verify_window()
    ensure(type(wire) is bytes and 0<len(wire)<=parent.round_envelope_budget,"not a single bounded native payment envelope")
    txid=transaction_id(loads(wire,max_bytes=parent.round_envelope_budget))
    advanced,seal=guarded.offer_exact(parent,wire,txid,visitor,keys)
    verify_window()
    # offer_exact persists the certified native seal before this external handoff.
    request=witness_h4_once(txid,seal,advanced.tip)
    verify_window()
    head,anchor,receipt=guarded.accept_witnessed(parent,seal,request,policy,pin,parent_anchor,backend,txid)
    ensure(head.height==4 and receipt["height"]==4 and receipt["id"]==txid
           and receipt["balances"][visitor]==84 and receipt["supply"]==10000,
           "unexpected durable H4 receipt")
    return head,anchor,receipt
