#!/bin/sh
# Stage only the public observer components. Installation leaves scheduling to the user.
set -eu
umask 077
repository=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
prefix=${SOURCE_MONITOR_STAGE_ROOT:-}
case "$prefix" in
    ""|/*) ;;
    *) echo "The staging root must be absolute." >&2; exit 1 ;;
esac
runtime="$prefix$HOME/.local/share/cryptogenesis-source-monitor"
unit_directory="$prefix${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
state="$prefix${XDG_STATE_HOME:-$HOME/.local/state}/cryptogenesis-source-monitor"

if [ -L "$runtime" ] || [ -L "$runtime/root" ] || [ -L "$runtime/app" ] || [ -L "$state" ]; then
    echo "Refusing a symbolic-link observer directory." >&2
    exit 1
fi
install -d -m 0700 "$runtime" "$runtime/root" "$state"
for directory in usr bin lib lib64 dev etc etc/ssl etc/ssl/certs                  opt opt/cryptogenesis-source-monitor var var/lib var/lib/cryptogenesis-source-monitor                  tmp var/tmp; do
    install -d -m 0755 "$runtime/root/$directory"
done
for file in resolv.conf hosts nsswitch.conf; do
    if [ ! -e "$runtime/root/etc/$file" ]; then
        install -m 0644 /dev/null "$runtime/root/etc/$file"
    fi
done

app=$(mktemp -d "$runtime/.app-XXXXXXXX")
trap 'rm -rf -- "$app"' EXIT HUP INT TERM
install -d -m 0700 "$app/cryptogenesis"
for module in __init__.py codec.py public_observations.py research_storage.py source_monitor.py; do
    install -m 0400 "$repository/cryptogenesis/$module" "$app/cryptogenesis/$module"
done
install -m 0400 "$repository/deploy/run-monitor.py" "$app/run-monitor.py"
if [ -e "$runtime/app" ]; then
    echo "The observer runtime already exists. Stop its timer and stage the update under a new installation directory." >&2
    exit 1
fi
mv -- "$app" "$runtime/app"

install -d -m 0700 "$unit_directory"
install -m 0644 "$repository/deploy/cryptogenesis-source-monitor.service" "$unit_directory/"
install -m 0644 "$repository/deploy/cryptogenesis-source-monitor.timer" "$unit_directory/"
echo "Installed the observer runtime and units."
echo "Verify: systemd-analyze --user verify $unit_directory/cryptogenesis-source-monitor.service $unit_directory/cryptogenesis-source-monitor.timer"
echo "Activate: systemctl --user daemon-reload && systemctl --user enable --now cryptogenesis-source-monitor.timer"
