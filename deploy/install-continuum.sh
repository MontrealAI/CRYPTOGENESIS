#!/bin/sh
# Stage the offline worker for the currently authorized research user.
set -eu
umask 077
repository=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
prefix=${CONTINUUM_STAGE_ROOT:-}
case "$prefix" in
    ""|/*) ;;
    *) echo "The staging root must be absolute." >&2; exit 1 ;;
esac
runtime="$prefix$HOME/.local/share/cryptogenesis-continuum"
units="$prefix${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
state="$prefix${XDG_STATE_HOME:-$HOME/.local/state}/cryptogenesis-continuum"

if [ -L "$runtime" ] || [ -L "$runtime/root" ] || [ -L "$runtime/app" ] || [ -L "$state" ]; then
    echo "Refusing a symbolic-link Continuum directory." >&2
    exit 1
fi
install -d -m 0700 "$runtime" "$runtime/root" "$state"
if [ -e "$runtime/app" ]; then
    echo "The Continuum runtime already exists. Stop its timer before staging a reviewed update." >&2
    exit 1
fi
for directory in usr usr/bin usr/lib usr/sbin bin sbin lib lib64 dev etc opt opt/cryptogenesis-continuum \
                 var var/lib var/lib/cryptogenesis-source-monitor var/lib/cryptogenesis-continuum tmp var/tmp; do
    install -d -m 0755 "$runtime/root/$directory"
done
install -m 0400 /dev/null "$runtime/root/etc/ld.so.cache"

app=$(mktemp -d "$runtime/.app-XXXXXXXX")
trap 'rm -rf -- "$app"' EXIT HUP INT TERM
install -d -m 0700 "$app/cryptogenesis" "$app/fixtures"
for module in __init__ archive assurance_requalification codec continuum continuum_missions continuity_program continuity_research crypto \
              frontier_replay frontier_change evidence_binding historical_compat ledger node public_observations regenesis_model research_quarantine \
              research_storage sovereign_portfolio source_monitor threat_graph wallet; do
    install -m 0400 "$repository/cryptogenesis/$module.py" "$app/cryptogenesis/$module.py"
done
for fixture in "$repository"/tests/fixtures/historical/manifest.json "$repository"/tests/fixtures/historical/*.origin.json \
               "$repository"/tests/fixtures/historical/*.jsonl.gz; do
    install -m 0400 "$fixture" "$app/fixtures/"
done
install -m 0400 "$repository/deploy/run-continuum.py" "$app/run-continuum.py"
mv -T -- "$app" "$runtime/app"

install -d -m 0700 "$units"
install -m 0644 "$repository/deploy/cryptogenesis-continuum.service" "$units/"
install -m 0644 "$repository/deploy/cryptogenesis-continuum.timer" "$units/"
echo "Staged Continuum at $runtime."
echo "Unit files: $units/cryptogenesis-continuum.service and $units/cryptogenesis-continuum.timer"
