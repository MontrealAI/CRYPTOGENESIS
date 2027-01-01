"""Bilingual HTML for the public, read-only TEST-Y checkpoint."""
from html import escape

from test_y_portal import EVIDENCE, GENESIS, HISTORY, LOCAL, NODE, OBSERVER, PAIRED, REPO, SERVICE, WALLET

EVENTS = (
    ('Founding review recorded', 'Examen fondateur consigné'),
    ('Builder funded', 'Financement du créateur'),
    ('Visitor funded', 'Financement du visiteur'),
    ('Osaka · register deployed', 'Osaka · déploiement du registre'),
    ('Osaka · 888 written', 'Osaka · inscription de 888'),
    ('Wasm · asset contract deployed', 'Wasm · déploiement du contrat d’actifs'),
    ('Wasm · fungible asset created', 'Wasm · création de l’actif fongible'),
    ('Wasm · 1,000 units issued', 'Wasm · émission de 1 000 unités'),
    ('Wasm · 37 units transferred', 'Wasm · transfert de 37 unités'),
    ('Wasm · unique asset created', 'Wasm · création de l’actif unique'),
    ('Wasm · NFT issued', 'Wasm · émission du jeton non fongible'),
    ('Wasm · NFT transferred', 'Wasm · transfert du jeton non fongible'),
    ('Payment · response lost, receipt recovered', 'Paiement · réponse perdue, reçu retrouvé'),
    ('Payment · before shutdown', 'Paiement · avant l’arrêt'),
    ('Payment · after cold restart', 'Paiement · après redémarrage à froid'),
)


def render(lang, home, net):
    def t(en, fr):
        return en if lang == 'en' else fr

    def download(name, label):
        item = net['downloads'][name]
        unit = t('MB', 'Mo')
        size = f"{item['bytes'] / 1_000_000:.2f}"
        if lang == 'fr':
            size = size.replace('.', ',')
        return (f'<a class="download" download href="{name}">{label} <span>↓ ZIP · {size} {unit}</span></a>'
                f'<small>SHA-256</small><code>{item["sha256"]}</code>')

    def row(r):
        n = r['height']
        amount = ''
        if 'amount' in r:
            amount = (f'<p>{r["actor"]} → {r["to"]} · {r["amount"]} {t("atoms", "atomes")} '
                      f'· {t("fee", "frais")} {r["fee"]}</p>')
        return f"""<details data-height="{n}" data-id="{r['id']}">
<summary><b>{n:02d}</b><span>{t(*EVENTS[n-1])}</span><samp>{r['id'][:12]}…</samp></summary>
<div class="detail">{amount}<small>{t("Envelope ID", "Identifiant de l’enveloppe")} · SHA-256</small>
<code>{r['id']}</code><small>{t("Block", "Bloc")}</small><code>{r['block']}</code>
<small>{t("State root", "Racine de l’état")}</small><code>{r['state_root']}</code>
<small>{t("Witness record", "Attestation")} · SHA-256</small><code>{r['witness_sha256']}</code>
<p>{' · '.join(r['validators'])} / {' · '.join(r['witnesses'])}</p></div></details>"""

    alt = t('fr.html', 'index.html')
    other = t('fr', 'en')
    blocks = t('Blocks', 'Blocs')
    tools = t('Downloads', 'Téléchargements')
    build = t('Developers', 'Développement')
    verify = t('Verify', 'Vérifier')
    title = t('Constitutional TESTNET', 'Réseau TEST constitutionnel')
    portal = REPO + 'tree/main/docs/test-y'
    src = REPO + 'blob/' + PAIRED + '/'
    lab = src + 'qualification/prague/'
    service = REPO + 'tree/' + SERVICE + '/research/genesis_test/constitutional_experiment/serve'
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; worker-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>TEST-Y · {title} · SOVEREIGN Ω</title>
<link rel="alternate" hreflang="{other}" href="{alt}">
<link rel="stylesheet" href="portal.css">
<script defer src="portal.js"></script>
</head>
<body>
<a class="skip" href="#verify">{verify}</a>
<header><a class="brand" href="../{home}">SOVEREIGN <em>Ω</em></a>
<nav><a href="#blocks">{blocks}</a><a href="#wallet">WALLET ∞</a><a href="#downloads">{tools}</a><a href="#build">{build}</a>
<a href="#agents">{t("AI", "IA")}</a></nav>
<a class="lang" href="{alt}" lang="{other}" hreflang="{other}">{t('Français','English')}</a></header>
<main>
<article class="hero">
<div><div class="kicker">v8.8.8 ∞　/　TEST-Y　/　{t('29 DEC 2026','29 DÉC. 2026')}</div>
<h1>{title}</h1>
<p>{t("See the first payment after a server restart. Check the signatures on all 15 blocks in your browser. No account or installation needed.", "Suivez un paiement après un arrêt complet du serveur. Vérifiez les signatures des 15 blocs dans votre navigateur, sans compte ni installation.")}</p>
<div class="actions"><a class="primary" href="#verify">{t("Verify the history", "Vérifier l’historique")} ↓</a>
<a href="../constitution/{home}">Constitution Ω ↗︎</a></div></div>
<aside><div class="kicker">{t("Certified checkpoint","Point de contrôle certifié")}</div>
<div class="number">15</div><div class="status">{t("Private network · Public access closed","Réseau privé · Accès public fermé")}</div></aside>
</article>
<div class="notice"><strong>{t("Can I join?", "Puis-je participer ?")}</strong>
{t("You can inspect and replay this snapshot. New wallets cannot receive or send on TEST-Y. It has no public faucet, RPC or validator enrollment. TEST has no monetary value.", "Vous pouvez consulter et rejouer cet historique. Aucun nouveau portefeuille ne peut recevoir ni envoyer de TEST sur ce réseau. Il n’y a ni distribution publique, ni RPC public, ni inscription de validateurs. Les TEST sont sans valeur monétaire.")}
<a href="{EVIDENCE}">{t("Field evidence", "Preuves de terrain")} ↗︎</a> · <a href="#transition">{t("Why is access closed?", "Pourquoi cet accès restreint ?")}</a></div>
<section id="verify" class="split">
<div><div class="kicker">01　/　{verify}</div>
<h2>{t("One history, two checks", "Un historique, deux vérifications")}</h2>
<p>{t("Your browser compares 31 records and checks ML-DSA-65 and SLH-DSA-SHA2-128f signatures. The separate observer replays the state changes, contracts and balances. Neither check establishes the current network height.", "Votre navigateur compare 31 fichiers et vérifie les signatures ML-DSA-65 et SLH-DSA-SHA2-128f. L’observateur indépendant rejoue les changements d’état, les contrats et les soldes. La hauteur actuelle du réseau reste inconnue.")}</p>
<small>{t("Original Genesis", "Genèse d’origine")} · SHA-256</small><code>{GENESIS}</code>
<p><a href="#observer">{t("Run a full replay", "Rejouer la chaîne")} ↓</a> · <a href="{service}">{t("Installed rules", "Règles installées")} ↗︎</a></p></div>
<div class="panel"><h3>{t("Check the signatures", "Vérifier les signatures")}</h3>
<div id="tools" hidden><button class="primary" id="start">{t("Verify 15 blocks", "Vérifier les 15 blocs")} ↗︎</button>
<label for="local">{t("Or check your saved TEST-Y-H15.zip locally", "Ou vérifier votre copie de TEST-Y-H15.zip ici")}</label>
<input type="file" accept=".zip" id="local"></div>
<noscript>{t("Enable JavaScript or run the observer.", "Activez JavaScript ou utilisez l’observateur.")}</noscript>
<p id="result" role="status" aria-live="polite">{t("Unchecked. No file is uploaded. Never select a wallet backup.", "En attente. Aucun fichier n’est transmis. Ne choisissez jamais une sauvegarde de portefeuille.")}</p>
{download(HISTORY,t("Signed records","Fichiers signés"))}</div></section>
<section id="blocks"><div class="kicker">02　/　{blocks}</div>
<h2>{t("From Genesis to block 15", "De la Genèse au bloc 15")}</h2>
<div class="metrics"><div><strong>1 000 000 000</strong>TEST</div>
<div><strong>3 / 4</strong>{t("Validators", "Validateurs")}</div><div><strong>2 / 3</strong>{t("Witnesses", "Témoins")}</div>
<div><strong>8 135</strong>{t("Visitor atoms left", "Atomes du visiteur restants")}</div></div>
<p>{t("All four validators share one host and operator. The visitor received 10,000 atoms at block 3. Payments of 250, 700 and 888 atoms plus 27 atoms in fees explain the closing balance. After a lost response, look up the original envelope. Never send it again.", "Les quatre validateurs ont un seul hôte et un même exploitant. Le visiteur a reçu 10 000 atomes au bloc 3. Trois paiements de 250, 700 et 888 atomes et 27 atomes de frais expliquent le solde final. En cas de réponse perdue, cherchez l’enveloppe d’origine. Ne renvoyez jamais le paiement.")}</p>
<div id="lookup" hidden><label for="query">{t("Block number or full envelope ID", "Numéro de bloc ou identifiant complet de l’enveloppe")}</label>
<input type="search" id="query" autocomplete="off" spellcheck="false" maxlength="128" placeholder="15 / d43b97d8…">
<div class="actions"><button class="primary" id="recover">{t("Verify a payment", "Vérifier un paiement")}</button>
<button id="example">{t("Try the lost response at block 13", "Essayer avec la réponse perdue au bloc 13")}</button></div>
<p id="recovery" role="status" aria-live="polite"></p>
<div id="portable" hidden>
<a id="saveReceipt" download>{t("Save this historical receipt", "Enregistrer ce reçu historique")} ↓ JSON</a>
<p>{t("Keep the original ID separately. Open the offline wallet, verify the archive and enter that ID to compare this file. The receipt alone proves nothing about settlement.", "Conservez l’identifiant d’origine séparément. Ouvrez le portefeuille hors ligne, vérifiez l’archive et entrez cet identifiant pour comparer le fichier. Le reçu seul ne prouve pas le règlement.")} <a href="#wallet">WALLET ∞ ↓</a></p>
</div></div>
<p id="absent" hidden role="status">{t("No match in blocks 1–15. This does not prove rejection.", "Aucun résultat parmi les blocs 1 à 15. Cela ne prouve pas un rejet.")}</p>
{''.join(row(r) for r in reversed(net['receipts']))}
</section>
<section id="wallet" class="split"><div><div class="kicker">WALLET ∞　/　TEST-Y</div>
<h2>{t("Your identity, offline", "Votre identité hors ligne")}</h2>
<p>{t("Create a local TEST-Y identity and recover it in another browser with your encrypted backup. The downloaded wallet also checks the signed history offline. No account, app installation or network profile required.", "Créez une identité TEST-Y locale puis retrouvez-la dans un autre navigateur avec votre sauvegarde chiffrée. Le portefeuille téléchargé vérifie aussi l’historique signé hors ligne. Aucun compte, logiciel à installer ou profil réseau requis.")}</p>
<p>{t("This does not enroll you. Funding and payments are closed.", "L’identité reste hors ligne. Les inscriptions, versements et paiements sont fermés.")}</p></div>
<div class="panel"><h3>{t("Open in your browser", "Ouvrir dans le navigateur")}</h3>
<ol><li>{t("Check the ZIP and extract it.", "Vérifiez et décompressez l’archive.")}</li>
<li>{t("Open WALLET-TEST-Y.html offline.", "Ouvrez WALLET-TEST-Y.html hors ligne.")}</li>
<li>{t("Save your encrypted backup. Recover in a clean browser and compare fingerprints.", "Enregistrez la sauvegarde chiffrée. Récupérez votre identité dans un navigateur vierge et comparez les empreintes.")}</li></ol>
{download(LOCAL, "WALLET ∞ · TEST-Y")}</div></section>
<section id="downloads"><div class="kicker">03　/　{tools}</div>
<h2>{t("Tools you can run", "Des outils à utiliser chez vous")}</h2>
<p>{t("Check each ZIP against an independent source before opening it. The RC9 kits are offline builds from the same tested revision. Neither kit enrolls a wallet or a node.", "Vérifiez chaque archive auprès d’une source indépendante avant de l’ouvrir. Les outils RC9 hors ligne proviennent de la même révision testée. Ils n’inscrivent aucun portefeuille ni nœud.")}</p>
<div class="cards">
<div id="observer"><h3>{t("Observer", "Observateur")}</h3><p>{t("Linux AMD64 · Docker. Replay the downloaded TEST-Y history without a signer. Inspect the receipt ID and verify the conserved supply.", "Linux AMD64 · Docker. Rejouez l’historique de TEST-Y sans signataire. Contrôlez l’identifiant du reçu et la conservation de la masse monétaire.")}</p>
{download(OBSERVER,t("Observer","Observateur"))}</div>
<div><h3>WALLET ∞ · RC9</h3><p>{t("Extract the ZIP and open the file ending in -browser.html locally. A separate trusted profile is required. For local TEST-Y recovery use the dedicated wallet above.", "Extrayez l’archive et ouvrez localement le fichier se terminant par -browser.html. Un profil de confiance distinct est requis. Pour TEST-Y, utilisez le portefeuille ci-dessus.")}</p>
{download(WALLET,"RC9 TEST")}</div>
<div><h3>NODE ∞</h3><p>{t("Start with START.md. The Linux x86-64 Docker rehearsal uses a separate fixture. For actual TEST-Y blocks, use the observer.", "Consultez START.md. La répétition Docker sous Linux x86-64 emploie un autre historique. Pour les vrais blocs de TEST-Y, utilisez l’observateur.")}</p>
{download(NODE,"RC9 TEST")}</div></div>
<p><a href="SHA256SUMS">SHA256SUMS</a> · <a href="{REPO}actions/runs/52572686841">{t("RC9 build", "Compilation RC9")} ↗︎</a> ·
<a href="{src}research/genesis_test/constitutional_testnet/PAIRED.md">{t("Rebuild both kits", "Reproduire les deux outils")} ↗︎</a> ·
<a href="{portal}/observer">{t("Docker quickstart", "Démarrage Docker")} ↗︎</a> · <a href="{REPO}releases">{t("Release archive","Archives des versions")} ↗︎</a></p>
</section>
<section class="split" id="build"><div><div class="kicker">04　/　{build}</div>
<h2>{t("Build an application", "Créer une application")}</h2>
<p>{t("Blocks 4–5 ran an Osaka EVM register. Blocks 6–12 deployed a native Wasm contract, issued fungible units and an NFT, and transferred both. ERC-20 and ERC-721 remain separate lab results. After block 12 the installed profile permits only the enrolled visitor’s payments to the builder.", "Les blocs 4 et 5 ont exécuté un registre EVM Osaka. Les blocs 6 à 12 ont déployé un contrat Wasm natif, émis des unités fongibles et un jeton unique, puis transféré les deux. ERC-20 et ERC-721 restent des essais distincts en laboratoire. Après le bloc 12, le profil installé autorise uniquement les paiements du visiteur inscrit au créateur.")}</p>
<p><a href="{src}docs/UNIVERSAL-PROGRAMMABILITY{t('','-FR')}.md">{t("Developer guide", "Guide de développement")} ↗︎</a> · <a href="{lab}assets/MATRIX.md">ERC ↗︎</a></p>
<p><a href="{lab}developer/MIGRATION.md">Solidity · Vyper · Hardhat · Foundry · ethers.js · viem · web3.js ↗︎</a></p></div>
<div id="agents"><div class="kicker">05　/　{t("AI agents","Agents IA")}</div>
<h2>{t("Read without signing", "Lire sans signer")}</h2>
<p>{t("Use the public JSON index for discovery. Check the original Genesis, then verify receipts against the signed archive. The endpoint and permission lists are empty. Never infer permission to spend from an index or a balance.", "Utilisez l’index JSON public. Vérifiez la Genèse d’origine et les reçus à partir de l’archive signée. Les listes de points d’accès et d’autorisations sont vides. Un index ou un solde ne donne aucun droit de dépenser.")}</p>
<p><a href="network.json">network.json</a> · <a href="{src}docs/BUILD-AND-AGENTS-{lang.upper()}.md">{t("Agent guide", "Guide des agents")} ↗︎</a></p>
<p><a href="{lab}participants/README.md">{t("Scope, budgets and revocation in the lab", "Mandats, budgets et révocation en laboratoire")} ↗︎</a></p></div>
</section>
<section id="transition" class="notice"><h2>{t("Can the rules change?", "Les règles peuvent-elles changer ?")}</h2>
<p>{t("The installed rules have no way to approve a successor. Each new block must contain exactly one payment from visitor to builder. No payment can enroll a wallet, deploy another contract or replace a validator. The founding mandate covers review only.", "Les règles installées ne permettent pas d’approuver une nouvelle version. Chaque nouveau bloc doit contenir un seul paiement de visitor à builder. Ce paiement ne peut inscrire un portefeuille, déployer un autre contrat ni remplacer un validateur. Le mandat fondateur se limite à l’examen.")}</p>
<p>{t("The observer checks this limit against the original software. Its result grants no rights. Agents can also recover a receipt locally with the original payment ID.", "L’observateur vérifie cette limite avec le logiciel d’origine. Son résultat ne confère aucun droit. Un agent peut aussi retrouver un reçu localement avec l’identifiant du paiement d’origine.")}</p>
<a href="transition.json">{t("Admission results", "Résultats d’admission")} · JSON</a>　<a href="{portal}/observer">{t("Repeat the check", "Répéter la vérification")} ↗︎</a></section>
</main>
<footer><a href="../{home}">SOVEREIGN Ω</a><a href="{portal}">{t("Source and recovery","Code et reprise")} ↗︎</a>
<a href="proof-notices.txt">{t("Licenses", "Licences")}</a><a href="{REPO}blob/main/SECURITY.md">{t("Security", "Sécurité")} ↗︎</a></footer>
</body></html>"""
