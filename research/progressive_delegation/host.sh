#!/bin/sh
# Isolated public TEST certificates only. No private review documents or network access.
set -eu
case "$1" in
  run) mode=rw; set -- run /history/out ;;
  verify) mode=ro; set -- verify /history/out "$2" ;;
  *) exit 2 ;;
esac
docker build -t delegation-test - <<'EOF'
FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends openssl libsodium23
EOF
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
  --user "$(id -u):$(id -g)" --tmpfs /tmp:rw,nosuid,size=512m -e HOME=/tmp \
  -v "$PWD:/source:ro" -v "$RUNNER_TEMP/proofs:/history:$mode" -w /source \
  delegation-test python -B -m "research.progressive_delegation.$1" "$2" ${3:+"$3"}
