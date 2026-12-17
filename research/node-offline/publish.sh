set -euo pipefail
test "$GITHUB_REPOSITORY" = MontrealAI/CRYPTOGENESIS
test "$GITHUB_REF" = refs/heads/test/node-offline-u1-publish
api="repos/$GITHUB_REPOSITORY"
tag=join1-node-offline-test-u1
target=677e617dc7c3db4eb61977aac3f21eea24ec10e0
kit=SOVEREIGN-NODE-Offline-TEST-u1-UNSIGNED.zip
title='SOVEREIGN Ω NODE ∞ · Offline u1 · UNSIGNED TEST'
stage="$RUNNER_TEMP/stage"
cd "$stage"
validate() {
  [[ "$1" =~ ^[0-9]+$ ]]
  gh api "$api/releases/$1" | jq -e --arg tag "$tag" --arg sha "$target" --arg title "$title" '
    .tag_name==$tag and .target_commitish==$sha and .name==$title and
    .author.login=="github-actions[bot]" and .prerelease and .draft' >/dev/null
}
verify() {
  local dest="$1" asset name
  mkdir "$dest"
  gh api "$api/releases/$id/assets" | jq -r '.[]|[.id,.name]|@tsv' > "$RUNNER_TEMP/assets"
  test "$(wc -l < "$RUNNER_TEMP/assets")" = 3
  while read -r asset name; do
    [[ "$asset" =~ ^[0-9]+$ && ( "$name" == "$kit" || "$name" == SHA256SUMS || "$name" == START-HERE.md ) ]]
    gh api -H 'Accept: application/octet-stream' "$api/releases/assets/$asset" > "$dest/$name"
    cmp "$name" "$dest/$name"
  done < "$RUNNER_TEMP/assets"
  (cd "$dest" && sha256sum -c SHA256SUMS)
}
echo '2f4c4b7478e721b5d488ea8a5ba08b5afb026add7b8612337b9a430588dca749  SHA256SUMS' | sha256sum -c -
sha256sum -c SHA256SUMS
if [ "$1" = stage ]; then
  id=$(gh api "$api/releases?per_page=100" | jq -r --arg t "$tag" '.[]|select(.tag_name==$t)|.id')
  if [ -z "$id" ]; then
    gh api "$api/git/matching-refs/tags/$tag" | jq -e 'length==0' >/dev/null
    id=$(gh api -X POST "$api/releases" -f tag_name="$tag" -f target_commitish="$target" -f name="$title" -F draft=true -F prerelease=true -f make_latest=false --jq .id)
  fi
  validate "$id"
  for name in "$kit" START-HERE.md SHA256SUMS; do
    if gh api "$api/releases/$id/assets" | jq -e --arg n "$name" 'all(.[]; .name!=$n)' >/dev/null; then
      gh api -X POST "https://uploads.github.com/$api/releases/$id/assets?name=$name" -H 'Content-Type: application/octet-stream' --input "$name" --jq .name
    fi
  done
  verify "$RUNNER_TEMP/download"
  echo "id=$id" >> "$GITHUB_OUTPUT"
elif [ "$1" = publish ]; then
  id=$2
  validate "$id"
  verify "$RUNNER_TEMP/recheck"
  cat > "$RUNNER_TEMP/notes" <<BODY
**Offline u1 · Unsigned TEST preview · Aperçu TEST non signé**

Open the local bilingual NODE dashboard on Ubuntu 24.04 LTS x86-64. Verify the bundled 11-block public example, retain 46 objects in local Helia IPFS, stop and replay with zero source reads. Start with **START-HERE.md**. No external serving, new keys, validator or public writes. No current balance or authenticated Founder upgrade. The optional closed h516 input stays with its custodian and is excluded from this download.

Ouvrez le tableau de bord bilingue sous Ubuntu 24.04 LTS x86-64. Vérifiez les 11 blocs de la démo, conservez 46 objets IPFS localement et relancez la vérification hors ligne. Consultez **START-HERE.md**. Aucun partage réseau ni paiement. Aucune signature de distribution. Les archives distinctes de 516 blocs sont exclues.

Node.js 24.22.3 · Python 3.12.16 · OpenSSL 3.5.10 · Helia 7.2.1

[Package source](https://github.com/$GITHUB_REPOSITORY/tree/$target/research/node-offline) · [Ubuntu download checks](https://github.com/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID)

**SHA-256**
~~~
$(cat SHA256SUMS)
~~~
BODY
  validate "$id"
  gh api -X PATCH "$api/releases/$id" -F draft=false -F prerelease=true -f make_latest=false -F body=@"$RUNNER_TEMP/notes" --jq .html_url
  gh api "$api/releases/$id" | jq -e --arg t "$tag" '.tag_name==$t and .prerelease and (.draft|not) and (.assets|length)==3' >/dev/null
  mkdir "$RUNNER_TEMP/public"
  for name in "$kit" START-HERE.md SHA256SUMS; do
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 5 --retry-all-errors --max-time 180 \
      "https://github.com/$GITHUB_REPOSITORY/releases/download/$tag/$name" -o "$RUNNER_TEMP/public/$name"
    cmp "$name" "$RUNNER_TEMP/public/$name"
  done
  cd "$RUNNER_TEMP/public"
  sha256sum -c SHA256SUMS
  sha256sum SHA256SUMS
  echo 'PASS public HTTPS byte comparison · three assets'
else
  exit 1
fi
