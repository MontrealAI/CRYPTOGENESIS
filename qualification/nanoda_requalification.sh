#!/usr/bin/env bash
set -euo pipefail

readonly old=0da9f98feadd3a0a2ef4b3dbcf52a298a6fef929
readonly candidate=7aa17cf6d5aca6a298db935f5a317076db2d1e25
readonly comparator=d03acab154d269c06e60e4de7e4cc85deebff94b
readonly exporter=076e8e57707e813375e8f9da8bf989799ace9680
readonly landrun=811cfff51ceaf3d9843708aa6d22e9b84ccac8b4
readonly source=487d55985d80f85f6b749248c513ec43eae38336
readonly rust=1.91.1

: "${PART:?}" "${OUT:?}" "${TOOLS_DIR:?}" "${GITHUB_WORKSPACE:?}"
export PATH="$(lean --print-prefix)/bin:$PATH"
rustup toolchain install "$rust" --profile minimal
rustc "+$rust" -Vv > "$OUT/rustc.txt"
{
    printf 'publisher %s\ncomparator %s\nexporter %s\nlandrun %s\n' "$source" "$comparator" "$exporter" "$landrun"
    printf 'nanoda-baseline %s\nnanoda-candidate %s\n' "$old" "$candidate"
    sha256sum "$(command -v lean)"
} > "$OUT/tool-commitments.txt"

fetch_pin() {
    local repo=$1 rev=$2 dest=$3
    git init -q "$dest"
    git -C "$dest" fetch -q --depth=1 "https://github.com/$repo.git" "$rev"
    git -C "$dest" checkout -q --detach FETCH_HEAD
    test "$(git -C "$dest" rev-parse HEAD)" = "$rev"
}

declare -a checkers=()
mkdir -p "$TOOLS_DIR"
for rev in "$old" "$candidate"; do
    dir="$TOOLS_DIR/nanoda-$rev"
    fetch_pin ammkrn/nanoda_lib "$rev" "$dir"
    sha256sum "$dir/Cargo.lock" >> "$OUT/tool-commitments.txt"
    cargo "+$rust" fetch --locked --manifest-path "$dir/Cargo.toml"
    /usr/bin/time -v -o "$OUT/build-$rev.resources" cargo "+$rust" build \
        --offline --locked --release --bin nanoda_bin --manifest-path "$dir/Cargo.toml"
    checkers+=("$dir/target/release/nanoda_bin")
    sha256sum "${checkers[-1]}" >> "$OUT/tool-commitments.txt"
done

fetch_pin leanprover/lean4export "$exporter" "$TOOLS_DIR/lean4export"
if [[ "$PART" = consensus ]]; then
    cd "$GITHUB_WORKSPACE"
    /usr/bin/time -v -o "$OUT/consensus-export.resources" python3 -m qualification.cross_round_proof \
        --lean-root "$(lean --print-prefix)" --exporter "$TOOLS_DIR/lean4export" \
        --nanoda-source "$TOOLS_DIR/nanoda-$old" --nanoda-bin "${checkers[0]}" \
        --nanoda-sha256 "$(sha256sum "${checkers[0]}" | cut -d ' ' -f1)" --output "$OUT/consensus"
    python3 -m qualification.nanoda_matrix --out "$OUT" --old "${checkers[0]}" --candidate "${checkers[1]}"
    exit
fi

fetch_pin leanprover/comparator "$comparator" "$TOOLS_DIR/comparator"
python3 "$GITHUB_WORKSPACE/qualification/nanoda_matrix.py" --instrument "$TOOLS_DIR/comparator/Main.lean"
git -C "$TOOLS_DIR/comparator" diff -- Main.lean > "$OUT/comparator-instrumentation.diff"
(cd "$TOOLS_DIR/comparator" && lake build comparator)
(cd "$TOOLS_DIR/lean4export" && lake build lean4export)
mkdir -p "$TOOLS_DIR/bin"
GOBIN="$TOOLS_DIR/bin" CGO_ENABLED=0 go install "github.com/zouuup/landrun/cmd/landrun@$landrun"
export COMPARATOR_LANDRUN="$TOOLS_DIR/bin/landrun"
export COMPARATOR_LEAN4EXPORT="$TOOLS_DIR/lean4export/.lake/build/bin/lean4export"
unset COMPARATOR_NANODA
comparator_bin="$TOOLS_DIR/comparator/.lake/build/bin/comparator"
sha256sum "$COMPARATOR_LANDRUN" "$COMPARATOR_LEAN4EXPORT" "$comparator_bin" >> "$OUT/tool-commitments.txt"

cfg="comparator-$PART.json"
jq -e '.enable_nanoda == true and (.external_kernels == null) and
       (.permitted_axioms | sort) == ["Classical.choice","Quot.sound","propext"]' "$cfg" >/dev/null
cp "$cfg" "$OUT/original-config.json"
jq --arg old "${checkers[0]}" --arg candidate "${checkers[1]}" \
    '.enable_nanoda = false | .external_kernels = {"nanoda-baseline":[$old],"nanoda-candidate":[$candidate]}' \
    "$cfg" > "$OUT/paired-config.json"
sha256sum "$OUT/original-config.json" "$OUT/paired-config.json" >> "$OUT/tool-commitments.txt"
status=0
/usr/bin/time -v -o "$OUT/comparator.resources" \
    lake env "$comparator_bin" "$OUT/paired-config.json" > "$OUT/comparator.log" 2>&1 || status=$?
python3 "$GITHUB_WORKSPACE/qualification/nanoda_matrix.py" \
    --out "$OUT" --part "$PART" --comparator-status "$status"
