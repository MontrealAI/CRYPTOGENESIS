# Sponsor recovery · TEST review only

The opening proposed amounts are sponsor 9799, alice 100, bob 100, recipient 1,
fees 0. These are account labels with no confirmed operators. No allocation change.
After 80 registrations alone the recipients hold 8000, fees 1120, sponsor 679,
and the three initial non-sponsor holders 201. Both states total 10000 TEST.
Further payments move balances and fees without issuing TEST.

Run check_grants.py with the reviewed P1 worker and the public h11.json.xz
fixture. From the directory containing this file with ROOT set to the extracted
P1 directory and FIXTURE set to the absolute archive path, run

    export HOST_PY=$(command -v python3.12)
    export NODE_OBSERVER="$ROOT/src/research/genesis_test/join/native/multiuser/live/continuous/commission/bridge/product/observe.py"
    export CRYPTOGENESIS_LIBSODIUM="$ROOT/lib/libsodium.so.23"
    PATH="$ROOT/bin:/usr/bin:/bin" "$ROOT/bin/worker" -IB check_grants.py "$FIXTURE"

The native replay checks 11 historical heights and receipts. A temporary
SQLite journal reopens after staging each of four existing registration IDs.
Prior prefixes stay PENDING. Repeated full evidence reconciles once. Pause
affects new grants only. Six historical transfers remain verifiable during
pause. The separate 80-grant arithmetic loop uses synthetic inputs only.

Never expose these helpers as network endpoints. The journal expects one
trusted local caller, default SQLite transaction handling, trusted time,
authenticated full history and already validated transaction inputs. It is
an alternative offline exercise to allowance.py, not a second active budget.
Live use still needs a rollback-resistant sponsor journal storing the exact
signed payload, nonce, expiry and chain pin before dispatch, independent
native verification and a field test of lost acknowledgments. No automatic
retry, refund, new transaction or re-signing on missing proof. The accounting
model cannot establish live finality or human uniqueness.
