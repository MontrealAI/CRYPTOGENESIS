# Source from this directory. Resolve only the checkout's own JOIN modules.
here=$(pwd -P)
live=$(cd ../../.. && pwd -P)
root=$(cd ../../../../../../../../.. && pwd -P)
export PYTHONPATH="$here:$here/../node_access:$live:$live/../../web:$root"
export PYTHONDONTWRITEBYTECODE=1
umask 077
