#!/bin/sh
set -eu
umask 077
root=$(/usr/bin/dirname -- "$(/usr/bin/readlink -f -- "$0")")
unset LD_LIBRARY_PATH LD_PRELOAD PYTHONPATH PYTHONHOME
exec "$root/python/bin/python3" -IB "$root/launch.py" "$@"
