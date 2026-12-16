# Cold browser replay after direct and relayed NODE recovery

[Exact tool inventories](../join1-download/MANIFEST.json) · [independent guest reboot evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7777432079)

The record in local.json describes pre-publication checks on one Debian x86-64 host. All paths use loopback. A fresh browser context checks 11 and 13 from separate directories recovered over direct libp2p and Circuit Relay v2 respectively. All source peers and the relay have already stopped. No listener starts on the first browser bootstrap port. The remaining Gateway Node serves public CIDs from each recovered directory. The browser must show the expected transaction, certified block, root and settlement. The browser leg here is HTTP loopback. The separate WebRTC check uses the unmodified routes/peers_trial.py from #200 against the extracted Website client and exercises HTTPS fallback.

Reproduce on a fresh machine with the dependencies in START-HERE.md, CHROMIUM set to the browser executable, and the four pinned ZIPs extracted alongside each other in Website, Gateway-Node, Proof-Mirror and NODE. Verify each inner SHA256SUMS first. Set SRC to the checkout and run from the directory holding the four extracted folders.

~~~sh
export D="$SRC/research/join1-download"
(cd NODE && bash "$D/mesh.sh")
PYTHONPATH="$PWD/Gateway-Node" python "$SRC/research/join1-verification/cold-browser.py" "$PWD/Website/client" "$PWD/NODE"
~~~

The 13-block work archive differs from the Website's seven-block preview and from the 96-block roster archive. No live payments are attempted here. The actual staged download result is tracked separately in [the Actions run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49841647209).

## Validator operation

The [separate Debian installer](https://github.com/MontrealAI/CRYPTOGENESIS/commit/6148808897128d703144285a454a35f3af4f4765) passed its installed two-boot test. Use the packaged control command as root inside that TEST guest. The reboot path closes the relay, waits on accepted intake, stops the signer, checks the saved checkpoint against all three journals and syncs the disk before asking systemd to restart. For a stopped guest use the poweroff subcommand through the same checks. Only the reboot and stop paths are demonstrated in the cited run.

~~~sh
sudo /opt/join-test/control reboot
~~~

For maintenance without reboot use `sudo /opt/join-test/control stop`. For controlled poweroff use `sudo /opt/join-test/control poweroff`. Stop on any unresolved mailbox, journal mismatch or active marker. Preserve the current disk. Never reset the chain or substitute an earlier image. Ordinary OS shutdown and accepted pending intake have [separate guest trials](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49842073185). No Ubuntu, physical-host, independent-operator or device qualification follows from virtual guest results.
