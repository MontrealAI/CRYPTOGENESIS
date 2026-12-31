"""Publish the verified, bounded MILLENNIUM Ω V5 research milestone (public aggregate only)."""
from html import escape
from json import dumps

EVIDENCE = "https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8242884956"
STATIC = ("millennium.html", "millennium-fr.html", "millennium-evidence.json")
AGGREGATE = {
    "schema": "sovereign-millennium-public-milestone/1",
    "campaign": "MILLENNIUM Ω V5",
    "status": "detached-verified-modeled-test-fixture",
    "constitutional_revision": "R3.18",
    "constitutional_disposition": "proposed-unchanged",
    "full_operational_cases_hold": 163,
    "same_origin": True,
    "preserved_prefix": {"first": 1, "last": 684},
    "resumed_suffix": {"first": 685, "last": 1953},
    "certified_blocks": 1953,
    "modeled_annual_observations": 1000,
    "independently_checked_balance_deltas": 1953,
    "post_genesis_signature_checks": 27890,
    "altered_signature_refusals": 27890,
    "openssl_disjoint_ranges": [
        {"first": 1, "last": 986, "original_checks": 14036, "altered_refusals": 14036},
        {"first": 987, "last": 1953, "original_checks": 13854, "altered_refusals": 13854},
    ],
    "validator_replacements": 34,
    "recovery_generations": 33,
    "settled_claims": {"total": 83, "independent": 42, "held_then_settled": 41},
    "original_receipt": {"height": 8, "amount_atoms": 888, "preserved": True},
    "conserved_TEST_tokens": 1000000000,
    "final_report_sha256": "3cb6985f1163dc4357cb58a09f72a5dd62ec4db613d127769ee367504699a852",
    "evidence_url": EVIDENCE,
    "scope": "Publicly derivable disposable fixture keys, common administration, modeled time, no claim of independent secret custody, adversary-resilient signers, physical time, field operation, production or perpetual guarantee.",
    "live_network": False,
    "real_SOV": False,
    "incremental_expenditure_CAD": 0,
}

def route(lang):
    return "millennium.html" if lang == "en" else "millennium-fr.html"

def notice(lang, prefix=""):
    en = lang == "en"
    heading = "MILLENNIUM Ω · 1,000 modeled years" if en else "MILLENNIUM Ω · 1 000 années modélisées"
    copy = ("1,953 certified TEST blocks on one continuing, independently replayed experimental history. Explore the evidence, recovery and limits."
            if en else "1 953 blocs TEST certifiés sur un même historique expérimental intégralement relu. Découvrez les preuves, la reprise et les limites.")
    action = "Explore the verified milestone" if en else "Découvrir le jalon vérifié"
    path = prefix + "governance/" + route(lang)
    return f'<section class="vision-section"><p class="eyebrow">{"Verified research milestone" if en else "Jalon de recherche vérifié"}</p><h2>{heading}</h2><p>{copy}</p><a class="button secondary" href="{path}">{action} ↗</a></section>'

def page(lang):
    en = lang == "en"
    tr = lambda a,b:a if en else b
    esc = lambda x:escape(str(x), quote=True)
    home, other = tr("index.html","fr.html"), route(tr("fr","en"))
    def metric(n,label):
        return f'<div class="metric"><strong>{esc(n)}</strong><span>{esc(label)}</span></div>'
    metrics = "".join([
        metric(tr("1,000","1 000"),tr("Modeled annual observations","Observations annuelles modélisées")),
        metric(tr("1,953","1 953"),tr("Certified TEST blocks","Blocs TEST certifiés")),
        metric(tr("27,890","27 890"),tr("Original signature checks","Vérifications de signatures originales")),
        metric(tr("1 billion","1 milliard"),tr("TEST conserved exactly","TEST conservés à l’identique")),
    ])
    recovery = "".join([
        metric("34",tr("Validator replacements","Remplacements de validateurs")),
        metric("33",tr("Recovery generations","Générations de rétablissement")),
        metric("83",tr("Claims settled","Créances réglées")),
        metric("888",tr("Original H8 receipt · atoms","Reçu original H8 · atomes")),
    ])
    digest = "<wbr>".join(AGGREGATE["final_report_sha256"][i:i+16] for i in range(0,64,16))
    policy = "default-src 'none'; img-src 'self'; style-src 'self'; script-src 'none'; base-uri 'none'; object-src 'none'; form-action 'none'"
    desc = tr("MILLENNIUM Ω: 1,000 modeled years, one resumed TEST origin, 1,953 certified blocks and 27,890 independently checked original signatures.",
              "MILLENNIUM Ω : 1 000 années modélisées, une même origine TEST reprise après interruption, 1 953 blocs certifiés et 27 890 signatures originales vérifiées indépendamment.")
    return f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="{esc(desc)}"><meta http-equiv="Content-Security-Policy" content="{policy}"><link rel="stylesheet" href="governance.css"><title>SOVEREIGN Ω | MILLENNIUM Ω</title></head><body>
<a class="skip" href="#main">{tr("Skip to content","Aller au contenu")}</a><nav aria-label="{tr("Main navigation","Navigation principale")}"><a class="brand" href="../{home}">🌌♾️ SOVEREIGN Ω</a><div class="navlinks"><a href="{home}">{tr("The Art of Governance ∞","L’art de gouverner ∞")}</a><a href="../constitution/{home}">Constitution Ω</a><a href="{other}" hreflang="{tr("fr","en")}">{tr("Français ↗","English ↗")}</a></div></nav>
<main id="main"><section class="hero"><img class="hero-art" src="continuity-plate.jpg" alt="{tr("An artistic illustration of continuity across generations, connecting archives and nodes.","Une représentation artistique de la continuité au fil des générations, reliant les archives et les nœuds.")}"><div class="hero-copy"><p class="eyebrow">SOVEREIGN Ω · v8.8.8 ∞ · {tr("Verified research milestone","Jalon de recherche vérifié")}</p><h1>MILLENNIUM Ω</h1><p class="sub">{tr("A thousand modeled years. One continuing history.","Mille années modélisées. Un même historique qui se poursuit.")}</p><p>{tr("After interruption, the same experimental origin was recovered and continued. All 1,953 certified blocks were independently replayed.","Après interruption, la même origine expérimentale a été retrouvée et son historique poursuivi. Les 1 953 blocs certifiés ont tous fait l’objet d’une relecture indépendante.")}</p><div class="actions"><a class="button primary" href="#results">{tr("Explore the results","Découvrir les résultats")} →</a><a class="button" href="{EVIDENCE}">{tr("Public verification record","Registre public de vérification")} ↗</a></div></div></section>
<aside class="status"><strong>{tr("MODELED TEST · 163 HOLD","TEST MODÉLISÉ · 163 EN ATTENTE")}</strong><span>{tr("Detached verification passed for this specific disposable TEST fixture. Frozen R3.18 remains proposed; no live network, real SOV, independent custody or production qualification follows.","La vérification détachée de cet environnement d’essai TEST jetable a abouti. R3.18 demeure un projet figé ; le résultat n’emporte aucune mise en service réelle, activation de SOV, qualification de la garde indépendante ou autorisation de production.")}</span></aside>
<section class="section" id="results"><p class="eyebrow">{tr("01 · The verified milestone","01 · Le jalon vérifié")}</p><h2>{tr("Continuity, demonstrated within a modeled horizon.","La continuité, démontrée dans un horizon modélisé.")}</h2><p class="muted">{tr("Not a simulation of a balance alone: a contiguous history with native certificates, independent balance-delta checks, individual signature checks, and deliberate refusal tests.","Il ne s’agit pas d’une simple simulation de solde : un historique continu, des certificats natifs, une vérification indépendante des variations de solde, des contrôles individuels de signature et des essais de refus.")}</p><div class="metrics">{metrics}</div><div class="decision-grid"><div class="decision"><strong>H1–684</strong><p>{tr("Original certified prefix preserved byte-for-byte after interruption.","Préfixe certifié initial préservé à l’identique après interruption.")}</p></div><div class="decision"><strong>H685–1953</strong><p>{tr("The same origin resumes and extends through a further 1,269 certified blocks.","La même origine reprend et se prolonge de 1 269 blocs certifiés.")}</p></div><div class="decision"><strong>H1–1953</strong><p>{tr("Full native replay and 1,953 independently checked balance deltas.","Relecture native intégrale et 1 953 variations de solde vérifiées indépendamment.")}</p></div></div></section>
<section class="section" id="continuity"><p class="eyebrow">{tr("02 · Authority and continuity","02 · Autorité et continuité")}</p><h2>{tr("Successors without a new origin.","Des successeurs sans nouvelle origine.")}</h2><div class="metrics">{recovery}</div><p>{tr("The 83 settled claims comprise 42 independent claims and 41 claims first held and later settled. The original 888-atom TEST payment at H8 remains independently verifiable.","Parmi les 83 créances réglées figurent 42 créances indépendantes et 41 créances initialement suspendues puis réglées. Le paiement TEST original de 888 atomes à H8 demeure vérifiable indépendamment.")}</p><p class="note">{tr("This demonstrates continuity in the qualified fixture: the same admitted history survived an interruption and successive modeled changes. It does not establish the ability to recover independent secret custody in the real world.","Cet essai démontre la continuité dans le cadre qualifié : le même historique admis a survécu à une interruption et à des changements modélisés successifs. Il n’établit pas la capacité de rétablir une garde indépendante des secrets en conditions réelles.")}</p></section>
<section class="section" id="verification"><p class="eyebrow">{tr("03 · Independent verification","03 · Vérification indépendante")}</p><h2>{tr("Every altered signature refused.","Chaque signature altérée a été refusée.")}</h2><p>{tr("Direct OpenSSL checks covered two disjoint ranges of the same origin: 14,036 original post-Genesis signatures at H1–986 and 13,854 at H987–1953. All 27,890 altered signatures were rejected. Earlier verified report and prefix tip were bound to the continuation.","Les vérifications directes par OpenSSL ont porté sur deux segments disjoints de la même origine : 14 036 signatures originales postérieures à la Genèse de H1 à H986, puis 13 854 de H987 à H1953. Les 27 890 signatures altérées ont toutes été rejetées. Le rapport antérieur vérifié et l’extrémité du préfixe ont été liés à la suite de l’historique.")}</p><p class="muted">{tr("Final aggregate report SHA-256 (published commitment):","SHA-256 du rapport agrégé final (engagement publié) :")}</p><p class="note" ><code>{digest}</code></p><div class="actions"><a class="button primary" href="{EVIDENCE}">{tr("Read the evidence record","Lire le registre des preuves")} ↗</a><a class="button" href="millennium-evidence.json" download>{tr("Public aggregate JSON","Agrégat public JSON")} ↓</a></div></section>
<section class="section" id="limits"><p class="eyebrow">{tr("04 · What remains","04 · Ce qui reste à établir")}</p><h2>{tr("Progress, not a claim of eternity.","Un progrès, non une preuve d’éternité.")}</h2><div class="legend"><div><strong>{tr("Modeled time","Temps modélisé")}</strong><p>{tr("A thousand modeled annual observations are not a thousand years physically elapsed.","Mille observations annuelles modélisées ne sont pas mille années réellement écoulées.")}</p></div><div><strong>{tr("Disposable test keys","Clés d’essai jetables")}</strong><p>{tr("Publicly derivable fixture keys deliberately enable deterministic recovery. Common administration does not establish independent secret custody or adversary-resilient signers.","Des clés d’essai publiquement dérivables permettent une reprise déterministe. L’administration commune n’établit ni la garde indépendante des secrets ni la résistance des signataires à un adversaire.")}</p></div><div><strong>{tr("R3.18 unchanged","R3.18 inchangé")}</strong><p>{tr("All 163 full operational cases remain HOLD. No adoption, field operation, production qualification or perpetual guarantee. C$0 incremental expenditure.","Les 163 cas de qualification opérationnelle complète demeurent en attente. Aucune adoption, exploitation en conditions réelles, qualification de production ni garantie perpétuelle. Aucune dépense supplémentaire (0 $ CA).")}</p></div></div><div class="actions"><a class="button" href="{home}">{tr("Explore the governance companion","Explorer le compagnon de gouvernance")}</a><a class="button" href="../constitution/{home}">{tr("Read the proposed Constitution","Lire le projet de Constitution")}</a></div></section></main><footer class="footer"><strong>🌌♾️ {tr("One Genesis. One Constitution. Infinite Evolution.","Une seule Genèse. Une seule Constitution. Une évolution infinie.")}</strong><p class="small">{tr("MILLENNIUM Ω V5 · Public documentary evidence, not a grant of authority.","MILLENNIUM Ω V5 · Preuves documentaires publiques, sans attribution de compétence.")}</p></footer></body></html>'''.encode()
def publish():
    return {route("en"): page("en"), route("fr"): page("fr"), "millennium-evidence.json": (dumps(AGGREGATE, ensure_ascii=False, indent=2) + "\n").encode()}
