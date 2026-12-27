#!/usr/bin/env bash
# Disposable TEST only. No host mounts or network access for runtime containers.
set -euo pipefail
umask 077
[[ $# == 2 && $1 == /* && $2 == /* && ! -e $2 && ! -L $2 ]]
repo=$1
out=$2
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
source_commit=b138de8383e7f8e1edbdca0d9e6e2896ffb500cc
[[ $(git -C "$repo" rev-parse "HEAD:cryptogenesis") == a2c5541b8a227869efdf96777f9b7bb97248795d ]]
[[ $(git -C "$repo" rev-parse "HEAD:qualification/test_fleet/recovery/custody.py") == 683c38d8ba1266c4be4876c344ca4dc452ac0682 ]]
id=rc7-$(python3 -IB -c 'import secrets; print(secrets.token_hex(12))')
temp=$(mktemp -d)
image="$id:lab"
volumes=()
containers=()
cleanup() {
    if (( ${#containers[@]} )); then
        docker rm -f "${containers[@]}" >/dev/null 2>&1 || true
    fi
    if (( ${#volumes[@]} )); then
        docker volume rm "${volumes[@]}" >/dev/null 2>&1 || true
    fi
    docker image rm "$image" >/dev/null 2>&1 || true
    rm -rf -- "$temp"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
mkdir "$temp/context"
git -C "$repo" archive --format=tar HEAD -- cryptogenesis qualification/test_fleet/recovery/custody.py |
    tar -xf - -C "$temp/context"
cp -- "$here"/{Dockerfile,guardian.py,validate.py} "$temp/context/"
docker build -t "$image" "$temp/context"
iid=$(docker image inspect --format '{{.Id}}' "$image")
for role in custody old new; do
    volume="$id-$role"
    docker volume create --label "disposable.rc7=$id" "$volume" >/dev/null
    volumes+=("$volume")
done
run=(docker run --pull=never --network=none --user=65532:65532 --read-only
     --security-opt=no-new-privileges --cap-drop=ALL --ulimit core=0
     --tmpfs /tmp:rw,noexec,nosuid,nodev,mode=1777)
vault=(--mount "type=volume,src=$id-custody,dst=/custody")
both=("${vault[@]}" --mount "type=volume,src=$id-old,dst=/old" --mount "type=volume,src=$id-new,dst=/new")
containers+=("$id-first")
"${run[@]}" -d --name "$id-first" "${both[@]}" "$iid" first >/dev/null
for role in old new; do
    containers+=("$id-$role")
    "${run[@]}" -d --name "$id-$role" --mount "type=volume,src=$id-$role,dst=/$role" "$iid" "$role" >/dev/null
done
await_line() {
    local end=$((SECONDS + 45))
    until docker logs "$1" | grep -Fxq "$2"; do
        if ((SECONDS > end)) || [[ $(docker inspect --format '{{.State.Running}}' "$1") != true ]]; then
            echo "Missing status: $2" >&2
            exit 1
        fi
        sleep .25
    done
}
await_line "$id-old" BOUND
await_line "$id-new" BOUND
await_line "$id-first" PAUSED
[[ $("${run[@]}" --rm "${vault[@]}" "$iid" contender) == BUSY ]]
docker kill --signal=KILL "$id-first" >/dev/null
[[ $(docker wait "$id-first") == 137 ]]
# A distinct container opens the original guard and restores the encrypted backup.
containers+=("$id-resume")
"${run[@]}" --name "$id-resume" "${both[@]}" "$iid" resume > "$temp/proof.json"
for role in old new; do
    [[ $(docker wait "$id-$role") == 0 ]]
done
await_line "$id-old" RETIRED
await_line "$id-new" CURRENT
[[ $("${run[@]}" --rm "${vault[@]}" "$iid" stopped) == STOPPED ]]
# Remove every retained Docker object containing data before starting a fresh verifier.
docker rm "${containers[@]}" >/dev/null
containers=()
docker volume rm "${volumes[@]}" >/dev/null
volumes=()
"${run[@]}" --rm -i "$iid" review < "$temp/proof.json" > "$temp/review.json"
python3 -IB - "$temp" "$source_commit" "$iid" <<'PY'
from hashlib import sha256
import json, sys
from pathlib import Path
work = Path(sys.argv[1])
row = json.loads((work / "review.json").read_bytes())
digest = sha256((work / "proof.json").read_bytes()).hexdigest()
if row["proof_sha256"] != digest or row["authority"] != "NONE" or row["live"] is not False:
    raise ValueError("public transcript")
record = dict(custody_source=sys.argv[2], image=sys.argv[3], proof_sha256=digest, live=False,
              authority="NONE", runtime_network="none", keyless_workers=2, denied_worker_commands=8,
              duplicate_guardian_refused=True, interrupted_exit=137, retired_worker_refused=True,
              restored_backup=True, persistent_stop=True, volumes_removed=True)
(work / "execution.json").write_text(json.dumps(record, sort_keys=True) + "\n", encoding="ascii")
print(json.dumps(record, sort_keys=True))
PY
mkdir -m 700 -- "$out"
cp -- "$temp"/{proof,review,execution}.json "$out/"
