# SOVEREIGN RESTORATION Ω · Recovery of the five TEST allocations

This is an opt-in, finite, disposable native experiment. It neither reads nor
changes LIGHT, TEST-Y, an existing validator store or a Financial Genesis.
No real identity, authority, account, private instrument or correspondence is
requested. The signing roles are software fixtures under one administration.
The experiment has no network listener. Its last block retires this origin.

## Reproduce and retain evidence

Use a clean checkout on Linux with Docker and an empty directory **outside**
the checkout. Never supply operational data. The public builder checks all
four published R3.11 documents byte for byte, including the full Stellar
English HTML `b3665674d1309c084c4ce4ffb81e8c193d9efd07b76265ff84886b4019453507`.
It references that complete text separately as Constitution, Charter and
assurance. See [public.py](public.py) for the explicit public register.
The underlying application is rebuilt from the pinned RC9 wheel with
the existing restoration builder and an isolated, host-bound TEST overlay.
The installed application fingerprint includes that overlay. Never substitute
it into an existing chain or treat the unmodified base as the tested runtime.

```sh
export box="$(mktemp -d)"
sh research/monetary_continuity/host.sh issue
sha256sum "$box/head.json"
```

Keep the printed checkpoint digest independently of the history. Transfer
only origin.json, head.json and all numbered block JSON records to a clean
reader with the same source revision. Set box to their absolute directory.
Compare the detached pin first, using the known digest as PIN.

```sh
printf '%s  %s\n' "$PIN" "$box/head.json" | sha256sum -c -
sh research/monetary_continuity/host.sh verify
```

The reader checks every native certificate without the producer, replays
each transaction under the installed rules and separately reconstructs
the allocation balances, policy changes, roster, vetoes, fee carry, credits,
mandate spending and outstanding claims. Signature verification uses the
same crypto implementation. The reader cannot sign. A fresh issue run uses
fresh random keys and a different origin. Never join two runs. GitHub's
short-lived artifact is transport only. A run log or head pin alone cannot
reconstruct a lost history.

**Private source review.** In an offline, clean, matching Python environment
as in [the earlier rehearsal](../restoration_trial/R311.md), pass an absolute
path to the actual private ZIP as the third argument of run.sh for both
issue and verify. Use a different empty private evidence directory. Keep
the archive and output off hosted CI. This route calls the existing recursive
R3.11 binder, checks the exact companion wheel before specialization and
uses a distinct profile. A public run cannot satisfy this check.

```sh
s=research/monetary_continuity
sh "$s/run.sh" issue "$private_box" "$private_archive"
sh "$s/run.sh" verify "$private_box" "$private_archive"
```

## Five replacement hosts

The hosted workflow runs the split mode. A producer posts only public
records through H27 and five proposed fresh backup policies. Five new
machines separately rebuild the application, replay that prefix and each
generate a new active credential for a single allocation. Each returns only
its public policy, possession proof and two exact prospective signatures
for renewal and one payment. These include the chain, nonce, version,
amount or policy and expiration. No signing key is transmitted. The producer
must still obtain ordinary reviewers, custody, G and finality as applicable.
An unmatched request or missing response stops the run. A seventh machine
checks the resulting 52 blocks. The whole workflow must be rerun together
on a new attempt because it never persists the credentials.

This tests actual replacement account signing and read-only reconstruction
within one CI administration. It assumes the transport and operator are
trusted. The producer retains all validator seats, the surviving recovery
signers and new backup credentials for the duration of the run. Every key
is disposable. No independent field custody, real-world proof of identity,
standing service, validator fencing or loss of all recovery anchors follows.
The single-host commands above use the same native procedure and generate
the replacement credentials locally.

## Acceptance trace

| Heights | Required observation |
| --- | --- |
| Origin | Valueless TEST, nine decimals, 10^18 atoms, distinct policies, four funded claim commitments, four Governors and four reviewers, exact recovery order and separate panels |
| 1–10 | Veto, 100 + 9 Treasury debit, four separate pre-authorized rescue credentials |
| 11–14 | Signed plan and separate personal mandate, community receipt, identity and custody findings, timely event hold with both panels and witness |
| 15–25 | Separate publication and notification commitments, simulated calendar windows, hearing and appeal, three Governor appointments followed by one reviewer appointment. One vacancy remains in each four-seat body |
| 26–29 | Restored G and resolution witness, same-holder activation with replacement coverage, separate personal account rekey and restored executive action |
| 30–37 | Four independently authorized reserve rekeys that consume their own rescue credentials |
| 38–46 | Four renewed reserve backups, then owner-authorized personal backup |
| 47–51 | Four distinct 100-atom claims paid once, each with nine fee atoms, then a one-atom owner transfer with nine fee atoms |
| 52 | Receipt-bound retirement, cold reconstruction and complete public replay |

The first Treasury payment and the four service payments use five gross
debits of 109 each. A separate owner debit costs 10. Of 54 fee atoms,
37 go to the collector and 17 to validator payees. The earlier recipient
gets 100 and the owner transfer adds 1 there. Direct institutional payments
to payee-1 remain vetoed. The veto does not cancel the validator's earned
share. Each due claim has a single payer, committed purpose, beneficiary,
rank, net and fee. The experiment covers fixed, fully funded claims.
A native TEST-only guard records each discharge, prevents other payments
from consuming its coverage and retains fingerprints of obsolete spending
and consumed recovery keys. Check all 18 retired public key fingerprints
through STOP. This deliberately small model binds one invoice per named
beneficiary for the duration of the experiment.
General insolvency, partial satisfaction, priority disputes and external
performance are outside this proof.

See [authority and remaining conditions](AUTHORITY.md). Formal status
remains **HOLD** even when both hosted jobs pass.
