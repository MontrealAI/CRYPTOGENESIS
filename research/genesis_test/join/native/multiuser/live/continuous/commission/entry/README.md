# Community entrance · Accès communautaire

**Private staging only.** The default build adds a status panel in both languages before the existing archived Community room on the [official website](https://montrealai.github.io/CRYPTOGENESIS/). No wallet, live counter, script, transfer or NODE request is added in this mode. The five-block archive, its warnings, proof links and original navigation stay in place. The project root remains the intended entry. Nothing here publishes, deploys or changes the private guest.

**Préparation privée uniquement.** La page française et la page anglaise distinguent les paiements communautaires de l’archive historique. Par défaut, les paiements sont fermés. La copie locale ne publie rien et ne modifie pas la VM. Les TEST n’ont aucune valeur monétaire.

## Reproduce

Use a clean export of the delivered website without Git metadata. The older gh-pages branch has a different snapshot. Review any change before updating the five frozen input digests in stage.py. For offline browser tests alone the following five inputs suffice. Never deploy this partial fixture. Use an empty working directory outside the repository. Run these commands from this entry directory. WEB is the absolute candidate/web path built in [NODE access](../node_access/README.md). CHROMIUM points to a verified Chromium executable. Use Python 3.12 with Playwright, aiohttp and cryptography.

```sh
set -eu
umask 077
: "${WEB:?}" "${CHROMIUM:?}"
work=$(mktemp -d)
PAGES="$work/public"
mkdir -p "$PAGES/genesis" "$PAGES/ecosystem"
for file in index.html fr.html style.css ecosystem/gateway.css genesis/home.css
do
  curl -fsS "https://montrealai.github.io/CRYPTOGENESIS/$file" -o "$PAGES/$file"
done
python -I -B stage.py "$PAGES" "$work/closed"
python -I -B ../node_access/build.py "$WEB" "$work/static"
node ../node_access/test_transport.mjs "$work/static"
python -I -B check.py "$PAGES" "$CHROMIUM" "$work/static"
```

The test checks that removing the inserted status panel reproduces both HTML documents, with the existing stylesheets byte-identical. It exercises language switching and checks for overflow at 320, 390 and 1280 CSS pixels. All browser requests are intercepted. Local images and fonts outside the five-file fixture are omitted. The pinned candidate must refuse a mismatched URL pin and an unreachable NODE. A disposable [route guard](../route/gate.py) supplies a real signed directory to the browser. The discovery module checks a synthetic anchor by CID and must classify a stale one-entry linked feed as stale with no gateway. This fixture exercises transport and refusal only. It supplies no valid native settlement proof.

## Private candidate

The optional candidate requires all four arguments together. Use `--build` with the original static build directory, `--trust` with the guard’s canonical **public** descriptor file, `--pin` with its independently authenticated SHA-256 digest and `--room` with the independently verified installed room digest. A pin read from the same unverified download cannot authenticate that download. Review every bootstrap hostname, network identity, directory key and the full delivered site before any use. The compiler cannot verify operating authorization, DNS ownership or billing.

The status panel links into the project-relative community directory. The selected page language is preserved in the link. The browser loads the pinned descriptor. The one-origin preview permits a single bootstrap while retaining support for up to six. Only enrolled origins may appear in the signed proof or gateway lists. Signaling is disabled. Adding another origin needs a reviewed descriptor and a new site build. Keep the same TEST session, history and signing custody. A sole origin is a single point of failure.

The static build keeps the native worker and all #208 files except discovery.js byte-identical. It preserves the private trial labels for this rehearsal. Do not host a wallet on a shared browser origin without reviewing every co-hosted application, service worker and publisher with access to that origin. A path is no storage isolation boundary. Use a separately approved wallet origin if exclusivity cannot be established. Keep Pages as the stable entry. Do not copy keys, journals or operator files into any static tree.

Before a public opening, verify the exact origin, deployed worker, signed directory renewal, actual native receipts, pending retries and return visits on cellular Safari and an independent desktop. Suspend writes at the gateway first. For a closed staging copy, rebuild from the original clean export with no candidate arguments. A cached page cannot revoke admission. Keep the original archive, receipts and wallet recovery data.
