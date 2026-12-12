#!/usr/bin/env bash
set -euo pipefail
interpreter=$(realpath -s "$1")
run=$(realpath "$2")
root=$(dirname "$(realpath "$0")")
"$interpreter" -I - "$run" "$root" <<'PY'
import json, sys
from pathlib import Path
from qualification import committee_evidence
sys.path.insert(0,sys.argv[2])
from exact_io import reader
run=Path(sys.argv[1])
with reader():
    report=committee_evidence.read(run/'report.json')
anchor=json.loads((run/'recovery-prior-anchor.json').read_text())
for name,value in [('terminal-checkpoint',report['checkpoint']),('first-checkpoint',{k:anchor[k] for k in ('chain_id','height','block_id','state_root')})]:
    (run/f'{name}.json').write_text(json.dumps(value,sort_keys=True)+'\n')
PY
witness_pin=$(sha256sum "$run/recovery-witness-policy.json" | cut -d' ' -f1)
at_time=$("$interpreter" -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["statement"]["issued_at"])' "$run/recovery-witness-checkpoint.json")
"$interpreter" -I "$root/exact_io.py" "$run" --seal-format component \
  --checkpoint "$run/terminal-checkpoint.json" --first-checkpoint "$run/first-checkpoint.json" \
  --witness-policy "$run/recovery-witness-policy.json" --witness-policy-sha256 "$witness_pin" \
  --witness-bundle "$run/recovery-witness-checkpoint.json" --at-unix "$at_time" \
  --certificate-transcript "$run/certificate-transcript-recheck.jsonl" > "$run/certificate-duties.json"
topology_args=()
if [ -f "$run/contacts/topology.json" ]; then
  topology_args=(--topology "$run/contacts/topology.json" --topology-sha256 "$(sha256sum "$run/contacts/topology.json" | cut -d' ' -f1)")
fi
"$interpreter" -I "$root/replay_reconcile.py" "$run" "$run/terminal-checkpoint.json" "${topology_args[@]}" > "$run/reconciliation.json"
