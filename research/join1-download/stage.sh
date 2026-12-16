set -euo pipefail
test "$GITHUB_REPOSITORY" = MontrealAI/CRYPTOGENESIS
test "$GITHUB_REF" = refs/heads/test/join1-proof-tools-rc1
api="repos/$GITHUB_REPOSITORY"
tag=join1-tools-test-20261216.1
target=f668b2513fcc75ea63efc4bd068188248442762f
title='SOVEREIGN Ω ∞ · TEST proof tools · r1 + mesh1'
run="https://github.com/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID"
mkdir -p "$RUNNER_TEMP/stage"
draft() {
  gh api "$api/releases?per_page=100" | jq -r --arg tag "$tag" '.[] | select(.tag_name==$tag) | .id'
}
validate() {
  gh api "$api/releases/$1" | jq -e --arg t "$tag" --arg sha "$target" --arg name "$title" '.tag_name==$t and .prerelease and .draft and .target_commitish==$sha and .name==$name and .author.login=="github-actions[bot]"' >/dev/null
}
if [ "$1" = download ]; then
  while read -r sha file; do
    [[ $sha =~ ^[a-f0-9]{40}$ && $file =~ ^SOVEREIGN-[A-Za-z0-9-]+\.zip$ ]]
    gh api "$api/git/blobs/$sha" --jq .content | base64 -d >> "$RUNNER_TEMP/stage/$file"
  done < blobs.txt
  cp MANIFEST.json START-HERE.md "$RUNNER_TEMP/stage"
  (cat ZIP-SHA256; sha256sum MANIFEST.json START-HERE.md) > "$RUNNER_TEMP/stage/SHA256SUMS"
  cd "$RUNNER_TEMP/stage"
  sha256sum -c SHA256SUMS
  id=$(draft)
  if [ -z "$id" ]; then
    gh api "$api/git/matching-refs/tags/$tag" | jq -e 'length==0' >/dev/null
    id=$(gh api -X POST "$api/releases" -f tag_name="$tag" -f target_commitish="$target" -f name="$title" -F draft=true -F prerelease=true -f make_latest=false --jq .id)
  fi
  validate "$id"
  for f in *.zip SHA256SUMS MANIFEST.json START-HERE.md; do
    exists=$(gh api "$api/releases/$id/assets" | jq --arg f "$f" '[.[] | select(.name==$f)]|length')
    if [ "$exists" = 0 ]; then
      gh api -X POST "https://uploads.github.com/$api/releases/$id/assets?name=$f" -H 'Content-Type: application/octet-stream' --input "$f" --jq .name
    fi
  done
  echo "release=$id" >> "$GITHUB_OUTPUT"
else
  id=$2
  validate "$id"
  cd "$RUNNER_TEMP/stage"
fi
mkdir "$RUNNER_TEMP/$1"
gh api "$api/releases/$id/assets" | jq -r '.[]|[.id,.name]|@tsv' > "$RUNNER_TEMP/list"
test "$(wc -l < "$RUNNER_TEMP/list")" = 7
while read -r asset file; do
  [[ "$file" != */* && -f "$file" ]]
  gh api -H 'Accept: application/octet-stream' "$api/releases/assets/$asset" > "$RUNNER_TEMP/$1/$file"
  cmp "$file" "$RUNNER_TEMP/$1/$file"
done < "$RUNNER_TEMP/list"
(cd "$RUNNER_TEMP/$1" && sha256sum -c SHA256SUMS)
if [ "$1" = publish ]; then
  validate "$id"
  cat > "$RUNNER_TEMP/body" <<BODY
**Valueless TEST only · Essai sans valeur monétaire**  
Start with **START-HERE.md** and the **Website** ZIP below. Open verified receipts locally in English or French. Linux x86-64. Aucun compte requis. Commencez par le guide et le ZIP Website.

- Website r1 opens historical receipts. Read-only preview.
- Gateway Node r1 serves approved transport roles. Intake writes only with explicit gateway configuration and a matching spool.
- NODE mesh1 replays and copies signer-free archives. Local proof writes only.
- Proof Mirror r1 retains public objects and audits a complete 96-block archive. No signing.

[Source $target](https://github.com/$GITHUB_REPOSITORY/commit/$target) · [Download qualification and receipts]($run) · [Test code](https://github.com/$GITHUB_REPOSITORY/tree/$GITHUB_SHA/research/join1-download) · [Gateway milestone](https://github.com/$GITHUB_REPOSITORY/issues/188#issuecomment-7776307662) · [NODE baseline](https://github.com/$GITHUB_REPOSITORY/issues/188#issuecomment-7776429015)

**Scope**  
Unsigned experimental tools. One isolated Linux runner. Chromium replay of #3 and #7 with the first route blocked, direct and Circuit Relay v2 NODE recovery on a separate history, cold native checks, corruption and mismatch refusals. These samples do not constitute one live chain. Validator runtime pending the separate installed two-boot trial. No live community URL, iPhone qualification, independent deployment or host-off result.

**SHA-256**

~~~
$(cat SHA256SUMS)
~~~
BODY
  gh api -X PATCH "$api/releases/$id" -F draft=false -F prerelease=true -f make_latest=false -F body=@"$RUNNER_TEMP/body" --jq .html_url
fi
