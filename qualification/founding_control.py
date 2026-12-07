"""Build an offline founder review from independently pinned public inputs."""

from argparse import ArgumentParser
from html import escape
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptogenesis import codec, wallet
from qualification import founding_genesis_readback


SCHEMA = "sovereign.founding-control-review.v1"
DIMENSIONS = (
    "software", "access", "validators", "security", "economics", "constitution", "genesis", "activation",
)
COPY = {
    "en": {
        "language": "Français", "alternate": "fr", "title": "The birth of a sovereign economy",
        "intro": "Review the verified founding inputs and see which decisions are still outstanding.",
        "review": "Review founding package", "activate": "Authorize genesis activation ∞",
        "held": "Activation requires independent qualification, adoption of the constitution and protected authorization.",
        "readiness": "Founding readiness", "unknown": "Evidence outstanding",
        "partial": "Partial evidence", "qualifying": "Qualifying",
        "supply": "Proposed genesis supply", "precision": "Decimals", "issuance": "Post-genesis issuance",
        "package": "Founding package", "proposal": "Proposed allocations", "bucket": "Allocation", "atoms": "Native atoms",
        "total": "Proposed total", "disclosure": "Exact commitments", "reports": "Machine-readable review",
        "local": "Offline review · public verification data",
        "names": ("Integrated software", "Sovereign access", "Validator infrastructure", "Security",
                  "Economic infrastructure", "Monetary constitution", "Genesis", "Activation"),
        "notes": (
            "The source is pinned for review. Hosted qualification is separate.",
            "Independent installation, recovery and spending evidence is required.",
            "The roster and observer leaf are pinned. Live operation and custody still require evidence.",
            "Independent security and custody decisions are required.",
            "Independent settlement and monetary conservation evidence is required.",
            "The proposed allocations reconcile exactly. Formal adoption is a separate decision.",
            "The SOV genesis and sealed consents match the pinned plan. The TEST identity was verified separately.",
            "The founding signature and protocol approvals are evaluated in protected authorization.",
        ),
        "roles": {
            "frontier-reserve": "Frontier reserve", "network-security": "Network security",
            "ecosystem": "Ecosystem", "treasury": "Treasury", "founder": "Founder",
        },
        "pins": ("Review commitment", "Reviewed source", "SOV chain", "TEST chain", "Opening state",
                 "Topology SHA-256", "Financial authority policy", "Proposal commitment"),
    },
    "fr": {
        "language": "English", "alternate": "en", "title": "La naissance d’une économie souveraine",
        "intro": "Examinez les éléments vérifiés et prenez connaissance des décisions encore requises.",
        "review": "Consulter le dossier fondateur", "activate": "Autoriser l’activation de la genèse ∞",
        "held": "L’activation exige une qualification indépendante, l’adoption de la constitution et une autorisation protégée.",
        "readiness": "État de préparation", "unknown": "Preuves attendues",
        "partial": "Preuves partielles", "qualifying": "En qualification",
        "supply": "Masse monétaire initiale proposée", "precision": "Décimales",
        "issuance": "Émission après la genèse",
        "package": "Dossier fondateur", "proposal": "Répartition proposée", "bucket": "Affectation",
        "atoms": "Atomes natifs",
        "total": "Total proposé", "disclosure": "Engagements exacts", "reports": "Dossier lisible par machine",
        "local": "Revue hors ligne · données publiques de vérification",
        "names": ("Logiciel intégré", "Accès souverain", "Infrastructure des validateurs", "Sécurité",
                  "Infrastructure économique", "Constitution monétaire", "Genèse", "Activation"),
        "notes": (
            "La révision est identifiée pour la revue. Sa qualification hébergée est distincte.",
            "Des preuves indépendantes d’installation, de récupération et de paiement sont requises.",
            "La liste et le certificat de l’observateur sont identifiés. L’exploitation et la garde restent à vérifier.",
            "Des décisions indépendantes sur la sécurité et la garde sont requises.",
            "Des preuves indépendantes de règlement et de conservation monétaire sont requises.",
            "La répartition proposée est exacte. Son adoption formelle demeure une décision distincte.",
            "La genèse SOV et ses consentements correspondent au plan. L’identité TEST a été vérifiée séparément.",
            "La signature fondatrice et les approbations protocolaires sont évaluées dans le processus protégé.",
        ),
        "roles": {
            "frontier-reserve": "Réserve Frontier", "network-security": "Sécurité du réseau",
            "ecosystem": "Écosystème", "treasury": "Trésorerie", "founder": "Fondateur",
        },
        "pins": ("Engagement de revue", "Révision examinée", "Chaîne SOV", "Chaîne TEST", "État initial",
                 "SHA-256 de la topologie", "Politique d’autorité financière", "Engagement de la proposition"),
    },
}
PIN_FIELDS = ("review", "reviewed_source", "chain_id", "test_chain_id", "genesis_state",
              "topology_sha256", "financial_authority", "proposal")
STYLE = """
:root{color-scheme:dark;--bg:#10131c;--panel:#181d29;--rule:#383f51;--text:#f2f4fa;
--muted:#c0c8d9;--accent:#d0c4ff;--ink:#1d1430}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:16px/1.55 system-ui,sans-serif}main,header,footer{width:min(100% - 2rem,68rem);margin:auto}
header{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:1rem;
padding:1.4rem 0;border-bottom:1px solid var(--rule)}a{color:var(--accent)}
:focus-visible{outline:3px solid #f4cb89;outline-offset:4px}.brand{font-size:1.12rem;font-weight:750}
.hero{padding:clamp(2.25rem,6vw,5rem) 0 2rem}h1,h2,h3,p{margin-top:0}
h1{max-width:17ch;font-size:clamp(2.5rem,7vw,5.1rem);letter-spacing:-.05em;line-height:1.05;margin-bottom:1.1rem}
h2{font-size:1.6rem;margin-bottom:1rem}h3{font-size:1rem;margin-bottom:.5rem}
p{max-width:66ch;color:var(--muted)}.actions{display:flex;flex-wrap:wrap;gap:.75rem;margin:1.3rem 0 .75rem}
.button,button{display:inline-flex;align-items:center;min-height:44px;padding:.57rem .95rem;
border:1px solid var(--rule);border-radius:.5rem;font:inherit;font-weight:650;text-decoration:none}
.button{background:var(--accent);color:var(--ink)}button:disabled{color:var(--muted);background:var(--panel)}
.grid{list-style:none;padding:0;display:grid;gap:.8rem;
grid-template-columns:repeat(auto-fit,minmax(min(100%,16rem),1fr));margin:0}
.grid li{padding:1rem;border:1px solid var(--rule);border-radius:.65rem;background:var(--panel)}
.grid p{margin:.65rem 0 0}.status{font-size:.88rem;color:var(--muted)}
.status[data-progress]{color:var(--accent)}#package{padding:2.5rem 0}table{width:100%;border-collapse:collapse}
caption{text-align:left;font-weight:650;padding-bottom:.7rem}
th,td{text-align:left;padding:.65rem;border-bottom:1px solid var(--rule)}
td,thead th:last-child{text-align:right;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
tfoot{font-weight:750}details{margin:1.3rem 0}summary{cursor:pointer;padding:.45rem 0}
dt{font-weight:700;margin-top:.7rem}dd{margin:0;overflow-wrap:anywhere;color:var(--muted);font-family:monospace}
footer{padding:1rem 0 2rem;border-top:1px solid var(--rule);color:var(--muted)}
@media(max-width:32rem){.button,button{width:100%;justify-content:center}th,td{padding:.55rem .25rem}
td,thead th:last-child{font-size:clamp(.78rem,3.25vw,.95rem);white-space:nowrap}}
"""


def review_package(genesis, consents, proposal, review, expected_review, topology_path, test_genesis):
    if type(test_genesis) is not dict:
        raise ValueError("Founding Control requires the independently pinned TEST genesis")
    readback = founding_genesis_readback.verify(
        genesis, consents, proposal, review, expected_review, topology_path, test_genesis=test_genesis,
    )
    evidence = codec.digest(readback["schema"], readback)
    verified = {"software", "validators", "constitution", "genesis"}
    return {
        "schema": SCHEMA,
        "readback": readback,
        "monetary_proposal": {field: proposal[field] for field in (
            "symbol", "decimals", "genesis_supply_whole_units", "post_genesis_issuance_atoms",
        )},
        "dimensions": {
            name: {"state": "QUALIFYING" if name == "genesis" else None,
                   "evidence": [evidence] if name in verified else []}
            for name in DIMENSIONS
        },
        "financial_authorization": {"available": False, "checked": False},
    }


def render(registry, language):
    copy = COPY[language]
    readback = registry["readback"]
    rows = []
    for name, label, note in zip(DIMENSIONS, copy["names"], copy["notes"], strict=True):
        result = registry["dimensions"][name]
        state = result["state"]
        if state == "QUALIFYING":
            text = copy["qualifying"]
        else:
            text = copy["partial"] if result["evidence"] else copy["unknown"]
        status = '<span class="status" data-progress>' if state == "QUALIFYING" else '<span class="status">'
        rows.append(f'<li><h3>{label}</h3>{status}{text}</span>'
                    f'<p>{note}</p></li>')
    allocations = "".join(
        f'<tr><th scope="row">{label}</th><td>{int(readback["allocations_atoms"][role]):,}</td></tr>'
        for role, label in copy["roles"].items()
    )
    pins = "".join(f'<dt>{label}</dt><dd>{escape(readback[key])}</dd>'
                   for key, label in zip(PIN_FIELDS, copy["pins"], strict=True))
    proposal = registry["monetary_proposal"]
    total = f'{int(readback["opening_supply_atoms"]):,}'
    supply = f'{proposal["genesis_supply_whole_units"]:,}'
    if language == "fr":
        allocations = allocations.replace(",", "\N{NARROW NO-BREAK SPACE}")
        total = total.replace(",", "\N{NARROW NO-BREAK SPACE}")
        supply = supply.replace(",", "\N{NARROW NO-BREAK SPACE}")
    return f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>SOVEREIGN Ω v1.0.0 · {copy['title']}</title><style>{STYLE}</style></head>
<body><header><span class="brand">🌌♾️ SOVEREIGN Ω v1.0.0</span>
<a href="review-{copy['alternate']}.html" hreflang="{copy['alternate']}"
lang="{copy['alternate']}">{copy['language']}</a></header>
<main><section class="hero"><h1>{copy['title']}</h1><p>{copy['intro']}</p>
<div class="actions"><a class="button" href="#package">{copy['review']}</a>
<button type="button" disabled aria-describedby="activation-hold">{copy['activate']}</button></div>
<p id="activation-hold">{copy['held']}</p></section>
<section aria-labelledby="readiness"><h2 id="readiness">{copy['readiness']}</h2>
<ul class="grid">{''.join(rows)}</ul></section>
<section id="package" aria-labelledby="package-title"><h2 id="package-title">{copy['package']}</h2>
<p>{copy['supply']} <strong>{supply} {proposal['symbol']}</strong><br>
{copy['precision']} <strong>{proposal['decimals']}</strong><br>
{copy['issuance']} <strong>{proposal['post_genesis_issuance_atoms']} {proposal['symbol']}</strong></p>
<table><caption>{copy['proposal']}</caption><thead><tr>
<th scope="col">{copy['bucket']}</th><th scope="col">{copy['atoms']}</th>
</tr></thead><tbody>{allocations}</tbody><tfoot>
<tr><th scope="row">{copy['total']}</th><td>{total}</td></tr></tfoot></table>
<details><summary>{copy['disclosure']}</summary><dl>{pins}</dl></details>
<a href="review.json">{copy['reports']}</a></section></main>
<footer>{copy['local']}</footer></body></html>
"""


def write_review(output, package):
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new review directory")
    with TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "review"
        staging.mkdir()
        wallet.write_json(staging / "review.json", package)
        for language in COPY:
            (staging / f"review-{language}.html").write_text(render(package, language), encoding="utf-8")
        os.rename(staging, output)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("genesis", "consents", "proposal", "review", "topology", "test-genesis", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--expected-review", required=True)
    args = parser.parse_args(argv)
    try:
        package = review_package(
            wallet.read_json(args.genesis), wallet.read_json(args.consents), wallet.read_json(args.proposal),
            wallet.read_json(args.review), args.expected_review, args.topology, wallet.read_json(args.test_genesis),
        )
        write_review(args.output, package)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(args.output / "review-en.html")


if __name__ == "__main__":
    main()
