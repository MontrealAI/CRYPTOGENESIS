#!/usr/bin/env bash
# Launch the supplied fresh AVD, retain its real startup log, run native instrumentation and stop only that emulator.
set -eu
if [[ $# != 5 ]]; then
  echo "Usage: bash run_android_watch.sh SDK_DIR FRESH_AVD emulator-EVEN_PORT CACHE_DIR RESULT_DIR" >&2
  exit 2
fi
sdk=$1
avd=$2
serial=$3
cache=$4
out=$5
if [[ ! $serial =~ ^emulator-([1-9][0-9]{3})$ ]]; then
  echo "A disposable Android Emulator serial is required." >&2
  exit 2
fi
port=${BASH_REMATCH[1]}
if (( port < 5554 || port > 5682 || port % 2 != 0 )); then
  echo "Choose an unused even Android Emulator port between 5554 and 5682." >&2
  exit 2
fi
mkdir -p "$out"
adb="$sdk/platform-tools/adb"
driver="$sdk/emulator/emulator"
qualification="$(cd "$(dirname "$0")" && pwd)/android_emulator.py"
boot_log="$out/emulator.log"
if [[ -e $boot_log ]]; then echo "Choose a new result directory to retain the earlier boot log." >&2; exit 2; fi
"$adb" start-server
if "$adb" -s "$serial" get-state >/dev/null 2>&1; then
  echo "The requested serial is already in use. Choose a fresh disposable port." >&2
  exit 2
fi
"$driver" -avd "$avd" -port "$port" -no-window -no-snapshot -no-audio -no-boot-anim -gpu swiftshader_indirect -accel on > "$boot_log" 2>&1 &
emulator_pid=$!
identified=false
cleanup() {
  status=$?
  trap - EXIT
  if [[ $identified == true ]]; then
    "$adb" -s "$serial" logcat -d -t 200 -s AndroidRuntime:E > "$out/android-errors.txt" 2>/dev/null || true
    "$adb" -s "$serial" emu kill >/dev/null 2>&1 || true
  fi
  kill "$emulator_pid" >/dev/null 2>&1 || true
  wait "$emulator_pid" 2>/dev/null || true
  exit "$status"
}
trap cleanup EXIT
booted=""
for _ in $(seq 1 160); do
  if ! kill -0 "$emulator_pid" 2>/dev/null; then
    cat "$boot_log" >&2
    exit 1
  fi
  booted=$("$adb" -s "$serial" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
  if [[ $booted == 1 ]]; then break; fi
  sleep 3
done
if [[ $booted != 1 ]]; then echo "The disposable emulator did not complete boot." >&2; exit 1; fi
actual_avd=$("$adb" -s "$serial" emu avd name | tr -d '\r' | head -n 1)
if [[ $actual_avd != "$avd" ]]; then echo "The booted AVD name differs." >&2; exit 1; fi
identified=true
"$adb" -s "$serial" shell input keyevent 82
python3 -B "$qualification" --sdk "$sdk" --serial "$serial" --cache "$cache" --boot-log "$boot_log" --out "$out"
