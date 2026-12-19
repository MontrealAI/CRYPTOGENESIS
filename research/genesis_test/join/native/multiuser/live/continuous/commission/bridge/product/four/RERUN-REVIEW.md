# Relay B corrective TEST review

The 4cd8f41 runbook requires A then B. A and B were dispatched together; this
is a verified sequencing miss, not proof of the original exception. No retained
application exception identifies that cause. The existing launcher and relay
startup cleanup could each mask a first error.

**Unchanged exact attested runtime:** 4cd8f41, attestation 83987855, full ZIP SHA
0b8d22974a5345c864c53e87af3e86a3c68623818a327cd674cd984395c9a5a5. No runtime
change is needed to enforce the A-ready barrier. No activation without separate
exact approval covering roles, current IPs/routes, disposable state, C$0 limits,
durable STOP and independently verified cutoff.

1. Preserve all prior governed STOP state. Do not clear STOP, extend deadline,
   reset quota or blindly retry. Stage equivalent verified bytes and fresh state
   directories for exact separately authorized rerun, no validator keys.
2. Start A only. Confirm fresh A listening within approved window on
   authenticated administrative channel. wait-for-a.py validates the retrieved
   event file and current deadline (not the source authenticity). Recheck A live
   right before B start. HOLD if absent, stale, stopped or ambiguous.
3. Start B exactly once, then require current B listening. This event follows
   successful pinned A dial, so it proves that readiness reached the application.
   If B refuses, stop all immediately, preserve evidence/state and report.
4. Only then start original source and mirror; mirror must retrieve pinned 10/10.
   Require a truly empty cold client's learned signed B route. Independently
   withdraw both A and original source and record WITHDRAWN for exact fresh plan
   digest. Require client 10/10 via B, then offline verification. Verify STOP,
   cleanup and all hosts stopped; no public activation or user asset.

**Candidate diagnostic code:** source-only, unsigned. Original admission, wire
and storage accounting, deadlines, STOP and route trust remain unchanged.
Allowlisted first-error phase/reason preserved separately from cleanup failure;
no credentials, peer IDs, paths, plan fields, raw error text or stack. A reviewed
new full runtime and authorized publisher attestation are required before using
these modified bytes on AWS. Local diagnostic tests are not deployed relay
readiness, public HTTPS, wider field, or future launch evidence.
