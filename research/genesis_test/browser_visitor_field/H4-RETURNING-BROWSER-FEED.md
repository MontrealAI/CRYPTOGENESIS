# Returning wallet: key-free Community TEST 00001 H3 feed

The existing certified chain and 100 TEST grant are unchanged. The former
browser feed pinned its wallet floor to Block 2 because it was built for new
registration. The return-only wallet must instead start from the already
funded Block 3. Retain the H1 reader pins and the exact previously served
H2 checkpoint separately; do not repin history to get a build to pass.

Use the authenticated original v3.3.3 stock browser port and review ZIP,
the preserved exact H1/H2 seals/checkpoints and prior served pins, and the
independently verified H3 seal/checkpoint and grant ID:

```sh
python3 build_h4_return_history.py --review "$REVIEW_ZIP" --port "$STOCK_PORT" \
  --block "$H1_SEAL" "$H1_WITNESS" --block "$H2_SEAL" "$H2_WITNESS" \
  --block "$H3_SEAL" "$H3_WITNESS" --prior-pins "$OLD_PINS" \
  --grant-id "$ORIGINAL_GRANT_ID" --out "$NEW_PRIVATE_SCRATCH"
```

A historical output is explicitly inactive and cannot be served as current.
Only use `--field-fresh` with a currently authenticated witness checkpoint
obtained under the separate private field authority; the archived expired
H3 witness is refused in that mode. For H4, use the same H3 wallet floor and
supply the exact independently observed single payment ID and native seal
plus the newly verified witness checkpoint; the browser receipt is checked
for one 7 TEST payment and 9 TEST fee. Never request or resend the original
grant to assemble a feed.

Offline evidence: real certified H3 yielded 13 content-addressed objects,
and the exact reserved-address EN/FR returning wallet rendered 22 files
with the old 100 TEST wallet binding and no grant route. The historical
feed had `fresh=false` and the live-mode attempt with the expired witness
refused before writing. No socket, payment, vault, signing, or activation
was involved. A new trusted private HTTPS origin, exact rendered live
package, independent stop controls, and separate physical test authorization
remain mandatory. Keep the proof files, wallet identity, and return status
out of public GitHub.
