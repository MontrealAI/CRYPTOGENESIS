"""Existing grant rejection only. No live signer, credentials or network."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from fresh_h45_journal import measured,held_journal
from fresh_h45_owner import Owner
from fresh_h45_receipts import digest
from test_fresh_h45_controller import fixture


def check(funded,directory):
    t=TestCase()
    p,d,_=fixture(funded)
    owner=Owner(funded,p,d,digest(d),1,None,lambda:120,lambda *args:True,lambda *args:True)
    bindings=measured(directory)
    with t.assertRaises(ValueError):
        measured(directory)
    tx=funded["seal"]["native_block"]["body"]["transactions"][0]
    request=dict(body=tx["body"],proof=tx["proof"])
    signer=Mock(side_effect=AssertionError("signer must remain unreachable"))
    with TemporaryDirectory() as root:
        once=held_journal(owner,Path(root).resolve(),bindings,signer)
        # Exercise the journal's own nonce fence, separately from intent validation.
        owner.phase="hold"
        owner.grant_id=digest(request)
        with t.assertRaisesRegex(ValueError,"outside the authorized sponsor operations"):
            once(owner.bank,request)
        with t.assertRaises(FileExistsError):
            once(owner.bank,request)
        signer.assert_not_called()
    print("Five measured sponsor dependencies, nonce-0 refusal, replay fence and no signer calls PASS")
