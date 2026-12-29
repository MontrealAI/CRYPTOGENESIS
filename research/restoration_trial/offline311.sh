#!/bin/sh
# Fresh, private TEST only. Run from the checkout root with absolute paths.
set -eu
umask 077
unset PYTHONPATH
export PYTHONDONTWRITEBYTECODE=1
s="$PWD/research/restoration_trial"
base=$1 archive=$2 dest=$3
pin=7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9
mkdir "$dest"
python "$s/bind311.py" "$archive" "$pin" "$dest/matrix.json" > "$dest/pins"
python -I "$s/rise_design.py" "$archive" "$dest"
python "$s/build.py" --review311 "$base" research/r2_restoration/opening.patch "$archive" "$dest/build" "$pin" > "$dest/build.txt"
(
    set -- "$dest"/build/*.whl
    test "$#" = 1
    printf '%s  %s\n' 10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4 "$1" | sha256sum -c -
    python -I -m zipfile -e "$1" "$dest/site"
    for module in aurarchy aur_cases rise rise_design rise_work rise_causal; do
        cp "$s/$module.py" "$dest/site/"
    done
    export PYTHONPATH="$dest/site:$s"
    for test in test_aur_cases test_rise_work test_rise_causal; do
        python -P "$s/$test.py"
    done
    python -P "$s/q20.py" run "$1" "$dest/history" > "$dest/run.json"
    python -P "$s/q20.py" replay "$1" "$dest/history" > "$dest/replay.json"
)
cd "$dest"
origin=$(python -I -c 'import json; print(json.load(open("history/trust"))["origin"])')
python -I "$s/aur_audit.py" "$origin" --rise311 > audit.json
python -I "$s/map311.py" "$dest" ${4:+"$4"}
python -I "$s/r311_view.py" "$dest"
cat replay.json
