#!/bin/sh
# Run from repository root. Requires the pinned RC9 wheel, private archive and out-of-band digest.
set -eu
export PYTHONDONTWRITEBYTECODE=1
umask 077
s=research/restoration_trial
base=$1
archive=$2
pin=$3
dest=$4
mkdir "$dest"
python "$s/bind34.py" "$archive" "$pin" > "$dest/target"
for mode in review forward; do
    python "$s/build.py" "--${mode}34" "$base" research/r2_restoration/opening.patch "$archive" "$dest/$mode" "$pin"
    python -m pip install --no-index --no-deps --no-compile --target "$dest/$mode/site" "$dest/$mode"/*.whl
done
PYTHONPATH="$dest/review/site:$PWD" R31_OUT="$dest/public" python "$s/trial.py" >"$dest/receipt"
PYTHONPATH="$dest/review/site" python "$s/verify.py" "$dest/public" "$dest/receipt" "$dest/target"
PYTHONPATH="$dest/forward/site:$PWD" FORWARD_OUT="$dest" python "$s/forward_trial.py" >"$dest/forward-receipt"
PYTHONPATH="$dest/forward/site" python "$s/forward_verify.py" --review34 "$dest" "$dest/forward-receipt" "$dest/target"
