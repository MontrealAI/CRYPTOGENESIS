#!/bin/sh
set -eu

# Run from the repository root with the R18 evidence and inputs present.
r18=docs/evidence/omega-ascension/calibration-inheritance
r19=docs/evidence/omega-ascension/productive-transcendence
run=$(mktemp -d)
trap 'rm -rf "$run"' EXIT HUP INT TERM

python3 -m unittest tests.test_mission_spec tests.test_calibration_inheritance tests.test_successor_observations
python3 -m qualification.calibration_inheritance_study run \
  --sources "$r18/sources.json" \
  --contract qualification/calibration_inheritance_contract.json \
  --freeze "$r18/freeze.json" \
  --freeze-sha256 a38fa006827ef8ac0e4c1d168988874fa05fb560ca9bdb55f846b3623f8a75c7 \
  --cases "$r18/requirements.json" \
  --cases-sha256 3f3d876fffbb3aa8a659683a9ffc728653a7ac8910912eb7c4c6e1e460776eca \
  --output "$run/results.json"
python3 "$r18/adjudicate.py" \
  --source-root . --report "$run/results.json" \
  --requirements "$r18/requirements.json" \
  --requirements-sha256 3f3d876fffbb3aa8a659683a9ffc728653a7ac8910912eb7c4c6e1e460776eca \
  --expected "$r18/expected.json" \
  --expected-sha256 bd2f5242f3ad1f25e28520c8d2d26b256de57b33393f0598429b5a33d4bdc7ad \
  --controls "$r18/controls.json" \
  --controls-sha256 04d9a66304969e4306f46200370dbb4b4ef44f527661302aeca24ade3b18eee2 \
  > "$run/adjudication.json"
review_pin=$(python3 -c 'from hashlib import sha256; from pathlib import Path; import sys; print(sha256(Path(sys.argv[1]).read_bytes()).hexdigest())' "$run/adjudication.json")
python3 -m qualification.mission_spec "$r19/calibration-review.mission.json" \
  --pin 112fdcc7597d7049a8baae77ea18408b9ba5323d5a8298e02b2ab1975c0e7139 \
  --evidence "historical-review=$r18/adjudication.json" \
  --evidence "restart=$r18/restart-restore.json" \
  --evidence "reconstruction=$run/adjudication.json" \
  --artifact-pin "reconstruction=$review_pin"
