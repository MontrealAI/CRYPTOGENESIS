set -euo pipefail
args=()
if [[ -c /dev/kvm ]]; then
  args+=(--device /dev/kvm --group-add "$(stat -c %g /dev/kvm)")
fi
program=driver
if [[ "${1:-}" == voters ]]; then program=power; fi
docker run --rm --entrypoint /usr/local/bin/python3 --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,nodev,mode=1777,size=256m \
  --cap-drop ALL --security-opt=no-new-privileges --user 65534:65534 \
  --pids-limit 128 --memory 6g "${args[@]}" omega-guest-lab:rc7 -IBu "/lab/$program.py"
