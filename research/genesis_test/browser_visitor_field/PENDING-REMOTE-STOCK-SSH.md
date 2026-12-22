# Disposable four-seat stock recovery over authenticated OpenSSH

This is TEST qualification, not AWS/EICE integration, authorization to write an
original disk, or readiness to activate. The managed Linux executor ran it
with ephemeral loopback listeners, simulated mount transitions and completely
generated disposable identities; no original custody or outbound connections.

## Reproduction

Use the exact pinned #295 kit/#310 fixture, exact source siblings and stock
controller/WAL/#304 paths from the companion #315 runbook:

    "$KIT/python/bin/python3.12" -ISB test_remote_stock_ssh.py \
      "$KIT" "$STOCK_CONTROLLER" "$WAL_SOURCE" "$STRICT_304"

The two Python sources require already-installed OpenSSH client/server, a
nonroot disposable Linux user and loopback network. No changes are made to
system sshd, users, app settings, firewall, SSH config or credentials. A private
temporary fixture root holds all generated throwaway keys and sockets. Force
commands relay only fixed stdin/stdout to one loopback disposable process with
a scratch one-use capability. No external target or arbitrary remote command
is accepted by the fixture.

Independent auth smoke:

    python3 -B test_disposable_ssh_auth_smoke.py

Exact SHA-256:
- Combined SSH fixture: 3056c2b1e92da9b55aaf2ba96a725052188134e76286b0017de580474a752db4
- Disposable SSH helper: f254eaa42afd3bee4093a8fe110004b4f2db696933371ca61479f13b86184d40
- Binary SSH auth smoke: f1b38fa349c8013f7f91c4878281dbdff4bd944f0b4748fd12f2cc060844428d

## Observed result

Combined fixture exited 0. Four independent strictly pinned localhost
OpenSSH sessions carried original #314 framed stdio into four guest/stock
process pairs. Wrong server pin and wrong client key were rejected for each
seat before its valid session. A binary auth smoke separately passed all four.

The test waits for actual unrelayed local protocol progress before terminating
the four initial disposable services. A fixed single sweep was insufficient
on one executor and is not used to infer a durable vote. The stock round
remains predecision before restoration. The recovery sent zero cold Admit,
exercised the unchanged #304 large-frame decoder with a real reply, and
yielded exactly one H3 (3/4 native and 2/3 witness), four matching durable
receipts, one exact ID, cleared queues and 10,000 TEST conserved. Original
fixture journal prior votes/outbox, inode and approval are preserved. All
four SSH clients returned normally, and every disposable guest/stock process
and loopback daemon was stopped. No keys, private IDs or raw output are stored
in this PR.

## Remaining operational dependency

The SSH interoperability question is now separately exercised end to end.
The field controller still must qualify the exact independently pinned EICE
launcher and original device lease, environment/profile pins and cutoff
composition: real originals' RW transition (not inferred from the disposable
scratch mount test), same physical lease through both phases, fresh witness
handoff, strict no-admit, exact host STOP/cleanup and private evidence export.
None of this grants authority to open the original chain or public TESTnet.
