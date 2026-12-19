# Private four-NODE TEST · Source decision

Use the complete transport profile from
[#285](https://github.com/MontrealAI/CRYPTOGENESIS/pull/285) at
`f80153057e776aede0999198a7fea2d96698aedd`. Its 17 files are locked in
TRANSPORT-MEMBERS.sha256. Keep the former #286 historical reader and its
21-CID test under source/ and check-c1-relay-retrieval.mjs for historical
reference only. No file from that reader is overlaid onto the transport.
The profile serves disposable TEST data, with no wallet, native payment,
validator, historical receipt or public gateway.

| Differing file | Selected #285 behavior |
| --- | --- |
| client-policy.mjs | Limit the borrower to the approved circuit without requiring the target IP. |
| commission-roles.mjs | Pass the approved manifest CID and reset the pull flag after closing a connection. |
| four-node-links.mjs | Avoid unsubscribing a service after shutdown. |
| replica.mjs | Require the approved ten-CID disposable manifest and transport protocol. The old reader has a different root, protocol and gateway. |
| route-availability.mjs | Accept a matching signed reservation against a pinned circuit digest, then clear availability on withdrawal. |

## Reproduction and evidence boundaries

1. Rebuild the pinned upstream B2 archive and verify its distinct provenance.
   Reproduce the #285 parent tar at
   `eaacdd40c2da4f3590d7ad20c4b5dbbdc3ee0c7337db9f721ac32500e48a411d`.
   [The earlier build](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50513826285)
   is evidence for this input only.
2. transport.py selects the TCP transport and removes unused WebRTC packages
   and minified browser bundles with their maps. It updates the installation
   instructions and regenerates the inventory. The launcher and role logic
   remain byte-identical to #285. The resulting tar is pinned at
   `1a582dfda9f9c4d21ac2f69a37bddbc35893bf712bec7cfa3452d59685d14191`.
3. Both builders run denied-start, signed discovery, role-address isolation,
   CID failure and offline recovery, persistent accounting and STOP checks
   against those selected files. Both must pass the five-process withdrawal
   test with an initially empty mirror and client in an isolated network
   namespace. This is one host and provides no field evidence. The recovered
   store test does not authorize resuming a stopped operational plan.
4. The B2 inventory covers the upstream dependencies. notices.py checks
   the actual installed subset and generates the shipped notices offline.
   The exact technical redistribution decision binds this selection and
   its notices. Its reference is an engineering record. It cannot supply
   an independent approving GitHub review, a legal opinion, field approval,
   or an attestation. Any unresolved rights question remains a release hold.
5. Require equal checksums for both source ZIPs, transport tars and complete
   envelopes. The envelope includes the fixed transport commit. The separate
   attestation binds its bytes to the protected publisher commit. Only a
   protected publisher push after review can enter the attestation job.
   A separate fresh runner verifies a new download. Neither job starts a
   service. VERIFY-TEST.md describes consumer verification and staging.

A change to the source, filtered payload, notices, installer, release envelope
or publisher requires renewed checks appropriate to the changed inputs.
Private AWS placement, independent-account resilience and public browser
settlement each require separate evidence and authorization.
