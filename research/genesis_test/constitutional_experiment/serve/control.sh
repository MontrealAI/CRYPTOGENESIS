#!/usr/bin/env bash
# No provisioning. Operate only the original private TEST project and image.
set -euo pipefail
[[ $# -ge 2 && -d $1 && ! -L $1 ]] || exit 2
root=$(realpath "$1")
action=$2
shift 2
id=$(cat "$root/project")
[[ $id =~ ^private-test-[a-f0-9]{24}$ ]] || exit 2
containers=()
missing=0
for seat in node1 node2 node3 node4; do
    if ! c=$(cat "$root/container-$seat") || [[ ! $c =~ ^[a-f0-9]{64}$ ]] ||
       ! labels=$(docker inspect --type container --format '{{index .Config.Labels "com.docker.compose.project"}} {{index .Config.Labels "com.docker.compose.service"}}' "$c") ||
       [[ "$labels" != "$id $seat" ]]; then
        echo "Missing or unconfirmed TEST seat $seat" >&2
        missing=1
        continue
    fi
    containers+=("$c")
done
if [[ $action == stop ]]; then
    for c in "${containers[@]}"; do docker stop "$c" || missing=1; done
    exit "$missing"
fi
[[ $missing == 0 ]] || exit 2
case $action in
    status) docker inspect --format '{{.Name}} {{.State.Status}} {{.RestartCount}}' "${containers[@]}"; exit 0 ;;
esac
pin=$(cat "$root/origin")
image=$(cat "$root/image")
[[ $pin =~ ^[a-f0-9]{64}$ && $image =~ ^sha256:[a-f0-9]{64}$ ]] || exit 2
for c in "${containers[@]}"; do
    [[ $(docker inspect --format '{{.Image}}' "$c") == "$image" ]] || exit 2
done
case $action in
    resume)
        # Docker start never creates a replacement container or image.
        docker start "${containers[@]}"
        exit 0 ;;
    reconcile) [[ $# == 0 ]] || exit 2; request=(reconcile) ;;
    pay) [[ $# == 1 && $1 =~ ^[1-9][0-9]{0,3}$ ]] || exit 2; request=(send --amount "$1") ;;
    *) echo 'Choose status, stop, resume, reconcile, or pay ATOMS.' >&2; exit 2 ;;
esac
for v in walletdata walletwrapping walletconfig; do
    [[ $(docker volume inspect --format '{{index .Labels "com.docker.compose.project"}}' "${id}_$v") == "$id" ]] || exit 2
done
[[ $(docker network inspect --format '{{.Internal}}' "${id}_private") == true ]] || exit 2
docker run --rm --pull never --network "${id}_private" --read-only --cap-drop ALL \
    --security-opt no-new-privileges --tmpfs /tmp:rw,nosuid,nodev,noexec,mode=1777 \
    --ulimit core=0 --user 10001:10001 --entrypoint /opt/runtime/bin/python3 \
    -v "${id}_walletdata:/wallet" -v "${id}_walletwrapping:/wrapping" -v "${id}_walletconfig:/config:ro" \
    "$image" -B -s -m newnet.client "${request[@]}" --genesis "$pin"
