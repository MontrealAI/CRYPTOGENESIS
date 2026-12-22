# Disposable combined pending-only native integration

This is a test, not operating authority. It does not connect to AWS, use SSH,
touch original volumes or load operating credentials. It creates disposable
native identities and fresh scratch stores. It pins and extends the exact #310
fixture with the #314 control plane, replacing only the final success path.

From this directory using the authenticated original #295 kit and exact sources
documented by #310:

    "$KIT/python/bin/python3.12" -ISB test_remote_stock_integration.py \
      "$KIT" "$STOCK_CONTROLLER" "$WAL_SOURCE" "$STRICT_304"

- Base fixture test_two_phase_pending.py SHA-256:
  10dc263d08dd37ef25ff2a29e2377d2a5613f03ccc023c86209242edc343b29e.
- Exact #304 decoder source SHA-256:
  6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05.
- Exact #314 guest/controller source SHA-256:
  0599179e6bf504adf620971a31b259bf0760f3e879f6179cf64a54208a25ddf9.
- Combined fixture source SHA-256:
  cc9441c349acb9c0411afa7c2b7f06d910ff9afaf6e05a5053abc7ad2b806c75.
- Exact copy-only WAL reader SHA-256:
  9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70.

Observed exit **0**. The base fixture established H2, admitted the one intended
grant to all four disposable seats, observed a partial poll round, and
terminated those four initial local daemons. Four separate persistent #314
guest processes then authenticated the complete current RO report set through
the separately staged 0600 fixture pin, repeated current gate checks, wrote
fsynced O_EXCL claims, and opened actual original-runtime stock subprocesses
over per-seat stdio. Kernel mount transitions were simulated, with real local
cooperative file leases. A post-restart measured native progress reply crossed
the ordinary string bound and passed the unmodified pinned #304 decoder.

The resume path issues **zero Admit**. It retains the same round inodes,
approvals, prior votes and outbox evidence. It accepted one exact H3
certificate (3/4 native + 2/3 history), retained four matching receipts,
cleared all four queues, verified all four persisted ledgers independently
after shutdown, and conserved exactly 10,000 TEST. All four stock/guest
processes exited. The existing negative tests still reject missing, changed,
stale, wrong-anchor, foreign and already-decided evidence; no live ID or raw
artifact is recorded.

**Still separate**: validate the production launcher binds all four pinned
EICE SSH sessions to their independently measured original instances/volumes,
runs RO preflight and transports the independent pin while the uninterrupted
provider/guest fences remain held, uses the exact measured stock wrapper and
bounded frame sizing, and independently enforces and checks STOP. Verify that
SSH stdout is exclusively framed and that EOF/refusal closes the stock runner
and attempts normal unmount before external STOP. This local qualification
does not show EICE or provider fencing, real original RW transition, signer
relocation, permissions, public openings, or authorization for one.
