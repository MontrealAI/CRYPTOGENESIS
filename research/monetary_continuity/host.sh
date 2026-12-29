#!/bin/sh
# Supply a clean Git checkout and a separate empty output folder for issue.
set -eu
: "${box:?absolute evidence directory required}"
case "$1" in issue|split|answer) mode=rw ;; verify) mode=ro ;; *) exit 2 ;; esac
docker build -t monetary-trial - <<'EOF'
FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends git openssl libsodium23 && python -m pip install pip==26.3 setuptools==84.2.1
RUN git config --system --add safe.directory /source
EOF
set -- "$1"
if [ "$1" = split ]; then
    set -- "$1" -d --name recovery-producer
else
    set -- "$1" --rm
fi
op=$1
shift
docker run "$@" -e ROLE --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
    --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,exec,nosuid,size=1g -e HOME=/tmp \
    -v "$PWD:/source:ro" -v "$box:/evidence:$mode" -w /source \
    monetary-trial sh research/monetary_continuity/run.sh "$op" /evidence
