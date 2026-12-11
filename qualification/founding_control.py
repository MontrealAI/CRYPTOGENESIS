"""Build an offline founder review from independently pinned public inputs."""

from argparse import ArgumentParser
from base64 import b64encode
from dataclasses import asdict
from datetime import UTC, datetime
from html import escape
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time

from cryptogenesis import codec, financial_gate, pre_genesis_continuity, wallet
from cryptogenesis.monetary_activity import financial_admission
from cryptogenesis.research_storage import read_bounded
from qualification import financial_continuity, founding_genesis_readback
from qualification.founding_monetary_rehearsal import VerifyOnlyCrypto
from qualification.unified_rules import StandardNativeLedger


SCHEMA = "sovereign.founding-control-review.v1"
SIGNING_REQUEST = "sovereign.founder-decision-request.v1"
DECISION_FILES = {
    "constitution_adoption": "constitution-adoption-request.json",
    "founder_activation": "genesis-activation-request.json",
}
CONTINUITY_DECISION = "continuity_adoption"
SIGNING_FILES = {**DECISION_FILES, CONTINUITY_DECISION: "continuity-adoption-request.json"}
CONTINUITY_COPY = {
    "en": {
        "title": "DYNASTY CONTROL Ω", "charter": "Exact continuity charter",
        "missing": "The pre-Genesis continuity instrument awaits authenticated review.",
        "holder-cleared": "The reviewers cleared the enrolled holder to proceed to protected decisions.",
        "preparation-only": "The authorized representative may perform the specified preparatory work. Genesis remains held.",
        "reauthorization-required": "A change to founding authority requires a newly reviewed and authorized package.",
        "held": "Genesis remains held pending resolution of the continuity evidence.",
        "adopted": "The protected continuity adoption signature is verified for this package.",
        "download": "Download continuity adoption request",
        "assurance": "Continuity assurance",
        "assurance_pending": "Continuity acceptance is pending.",
        "assurance_accepted": "The protected continuity signature was verified with the independent founding review.",
        "assurance_scope": "This offline receipt records the status at verification time.",
        "personal": "Personal custody and inheritance require their own signed arrangements.",
        "corporate": "Ownership and voting control require the applicable corporate instruments.",
        "operational": "Qualified operators may continue activities within their standing mandates.",
    },
    "fr": {
        "title": "DYNASTY CONTROL Ω", "charter": "Texte exact de la charte de continuité",
        "missing": "L’instrument de continuité prégenèse attend une revue authentifiée.",
        "holder-cleared": "Les autorités de revue ont confirmé que le titulaire inscrit peut passer aux décisions protégées.",
        "preparation-only": "La personne mandatée peut accomplir les travaux préparatoires prévus. La genèse demeure suspendue.",
        "reauthorization-required": "Un changement de titulaire exige une nouvelle revue et de nouvelles autorisations.",
        "held": "La genèse demeure suspendue tant que les preuves de continuité restent à clarifier.",
        "adopted": "La signature protégée d’adoption de la continuité est vérifiée pour ce dossier.",
        "download": "Télécharger la demande d’adoption de la continuité",
        "assurance": "Attestation de continuité",
        "assurance_pending": "L’acceptation de la continuité est en attente.",
        "assurance_accepted": "La signature protégée de continuité a été vérifiée avec la revue indépendante du dossier fondateur.",
        "assurance_scope": "Ce reçu hors ligne indique l’état au moment de la vérification.",
        "personal": "La garde des biens personnels et leur transmission exigent des actes distincts.",
        "corporate": "La propriété et les droits de vote relèvent des actes corporatifs applicables.",
        "operational": "Les exploitants qualifiés peuvent poursuivre les activités prévues par leurs mandats permanents.",
    },
}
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
        "review_verified": "Independent authority review verified",
        "decisions_verified": "Protected founder decisions verified",
        "verified_at": "Verified at", "valid_until": "Review valid until",
        "verified_hold": "The enrolled operators handle commissioning through the protected activation path.",
        "adopted": "The enrolled founder’s separate adoption signature is verified for this package.",
        "authorized": "The enrolled founder’s separate activation signature and authority quorum are verified.",
        "reviewed": "Authenticated review", "terms": "Exact constitutional terms",
        "observation_title": "Certified network observation", "observation_intro": "Review the witnessed network checkpoint and founding record.",
        "first_block": "First certified block", "observed_at": "Founding observation time",
        "opening_witness_time": "Independent opening witness time",
        "height": "Verified height", "tip": "Certified block", "validators": "Active validators",
        "checkpoint_expires": "Checkpoint evidence valid until", "observation_anchor": "Retained checkpoint commitment",
        "decision_requests": "Protected founder signing",
        "decision_instructions": "Review the exact terms, then download each request for your protected signer.",
        "constitution_adoption": "Download constitution adoption request",
        "founder_activation": "Download genesis activation request",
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
        "review_verified": "Revue des autorités indépendantes vérifiée",
        "decisions_verified": "Décisions protégées du fondateur vérifiées",
        "verified_at": "Vérifié le", "valid_until": "Revue valide jusqu’au",
        "verified_hold": "Les exploitants inscrits procèdent à la mise en service par la voie d’activation protégée.",
        "adopted": "La signature distincte d’adoption du fondateur inscrit est vérifiée pour ce dossier.",
        "authorized": "La signature distincte d’activation du fondateur inscrit et le quorum sont vérifiés.",
        "reviewed": "Revue authentifiée", "terms": "Texte exact de la constitution",
        "observation_title": "Observation certifiée du réseau",
        "observation_intro": "Consultez le point de contrôle attesté du réseau et le dossier fondateur.",
        "first_block": "Premier bloc certifié", "observed_at": "Heure de l’observation fondatrice",
        "opening_witness_time": "Heure de l’attestation indépendante de l’ouverture",
        "height": "Hauteur vérifiée", "tip": "Bloc certifié", "validators": "Validateurs actifs",
        "checkpoint_expires": "Preuve du point de contrôle valide jusqu’au",
        "observation_anchor": "Engagement du point de contrôle à conserver",
        "decision_requests": "Signature protégée du fondateur",
        "decision_instructions": "Examinez le texte exact, puis téléchargez chaque demande pour votre dispositif de signature protégé.",
        "constitution_adoption": "Télécharger la demande d’adoption de la constitution",
        "founder_activation": "Télécharger la demande d’activation de la genèse",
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
code{overflow-wrap:anywhere}
footer{padding:1rem 0 2rem;border-top:1px solid var(--rule);color:var(--muted)}
pre{white-space:pre-wrap;overflow-wrap:anywhere;max-width:70ch;font:inherit}
@media(max-width:32rem){.button,button{width:100%;justify-content:center}th,td{padding:.55rem .25rem}
td,thead th:last-child{font-size:clamp(.78rem,3.25vw,.95rem)}}
"""


def _certified_observation(chain, admission, directory, opening_witness_pin, witness_pin, now, minimum_height,
                           previous_checkpoint, **repository_scope):
    inputs = financial_continuity.witnessed_inputs(
        chain, admission, directory, at_unix=now, opening_witness_pin=opening_witness_pin, witness_pin=witness_pin,
        minimum_height=minimum_height, previous_checkpoint=previous_checkpoint,
        **repository_scope,
    )
    return financial_continuity.observe(chain, **inputs)


def review_package(genesis, consents, proposal, review, expected_review, topology_path, test_genesis, *,
                   admission=None, at_unix=None, observation=None, opening_witness_pin=None, witness_pin=None,
                   minimum_height=1, previous_checkpoint=None, repository_release=None, repository_policy_pin=None):
    if type(test_genesis) is not dict:
        raise ValueError("Founding Control requires the independently pinned TEST genesis")
    if observation is not None and (admission is None or not opening_witness_pin or not witness_pin):
        raise ValueError("Certified observation requires the founding approval and both independent witness policy pins")
    if observation is None and (any((opening_witness_pin, witness_pin, previous_checkpoint)) or minimum_height != 1):
        raise ValueError("Checkpoint pins require certified observation evidence")
    readback = founding_genesis_readback.verify(
        genesis, consents, proposal, review, expected_review, topology_path, test_genesis=test_genesis,
        repository_release=repository_release,
    )
    evidence = codec.digest(readback["schema"], readback)
    verified = {"software", "validators", "constitution", "genesis"}
    package = {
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
    if admission is not None:
        repository_scope = {"repository_release": repository_release, "repository_policy_pin": repository_policy_pin}
        chain = StandardNativeLedger(genesis, VerifyOnlyCrypto())
        now = int(time()) if at_unix is None else at_unix
        observed = None
        if observation is not None:
            observed = _certified_observation(chain, admission, observation, opening_witness_pin, witness_pin, now,
                                             minimum_height, previous_checkpoint, **repository_scope)
            package["certified_observation"] = {
                "checkpoint": observed["checkpoint_anchor"], "checkpoint_valid_until": observed["checkpoint_valid_until"],
                "first_block": observed["first_block"], "observed_at": observed["commissioned_at"], "verified_at": now,
                "active_validators": observed["validator_count"], "opening_witness_time": observed["opening_witness_time"],
                "opening_witness_pin": observed["opening_witness_pin"],
            }
        observed_at = observed["commissioned_at"] if observed else now
        readiness = financial_admission(chain, admission, (), observed_at, founding_review=True, **repository_scope)
        if (readiness.chain_id, readiness.release_sha, readiness.topology_sha256) != (
                readback["chain_id"], readback["reviewed_source"], readback["topology_sha256"]):
            raise ValueError("Authority review differs from the pinned founding readback")
        authority_review = asdict(readiness)
        if readiness.continuity is None:
            del authority_review["continuity"]
        package["authority_review"] = {**authority_review, "verified_at": observed_at}
        for dimension, labels in (("software", (readiness.commitments["release_manifest"],)),
                                  ("validators", (readiness.evidence["operators"],)),
                                  ("security", (readiness.evidence["security"], readiness.evidence["hardware"])),
                                  ("access", (readiness.evidence["recovery"],)),
                                  ("economics", (readiness.evidence["economics"],))):
            package["dimensions"][dimension] = {"state": "QUALIFYING", "evidence": list(labels)}
        activation_file = admission / "activation-approval.json"
        if observed or activation_file.exists() or activation_file.is_symlink():
            granted = financial_admission(chain, admission, (), observed_at, **repository_scope)
            if granted.approval_id != readiness.review_id or granted.founding_decisions is None:
                raise ValueError("Founder decisions differ from the authenticated authority review")
            if observed and granted.approval_id != observed["approval_id"]:
                raise ValueError("Founding observation differs from the authenticated approval")
            decisions = granted.founding_decisions
            receipt = asdict(decisions)
            if decisions.continuity_adoption_id is None:
                del receipt["continuity_adoption_id"]
            package["financial_authorization"] = {"available": False, "checked": True, "decisions": receipt}
            for dimension, receipt in (("constitution", decisions.adoption_id), ("activation", decisions.activation_id)):
                package["dimensions"][dimension] = {"state": "QUALIFIED", "evidence": [receipt]}
        elif readiness.continuity is None or readiness.continuity.clears_founding:
            authority = wallet.read_json(admission / "founding-review.json")
            statement = authority["statement"]
            if codec.digest("financial-activation", statement) != readiness.review_id:
                raise ValueError("Authority review changed after authentication")
            messages = {
                "constitution_adoption": financial_gate.constitution_message(statement),
                "founder_activation": financial_gate.founder_activation_message(statement),
            }
            if readiness.continuity is not None:
                messages[CONTINUITY_DECISION] = pre_genesis_continuity.adoption_message(statement)
            package["founder_signing_requests"] = {
                decision: {
                    "schema": SIGNING_REQUEST, "decision": decision, "review_id": readiness.review_id,
                    "authority_policy": readback["financial_authority"], "statement": statement,
                    "transcript_base64": b64encode(message).decode("ascii"),
                }
                for decision, message in messages.items()
            }
    return package


def _utc_timestamp(seconds):
    try:
        return datetime.fromtimestamp(seconds, UTC).isoformat()
    except (OverflowError, OSError, ValueError):
        return f"{seconds} Unix seconds"


def _continuity_panel(registry, language, charter):
    copy = CONTINUITY_COPY[language]
    continuity = registry.get("authority_review", {}).get("continuity")
    decisions = registry["financial_authorization"].get("decisions", {})
    status = copy[continuity["disposition"]] if continuity else copy["missing"]
    adopted = f'<p>{copy["adopted"]}</p>' if decisions.get("continuity_adoption_id") else ""
    terms = (f'<details><summary>{copy["charter"]}</summary><pre>{escape(charter)}</pre></details>'
             if charter else "")
    return (f'<section aria-labelledby="continuity-title"><h3 id="continuity-title">{copy["title"]}</h3>'
            f'<p>{status}</p>{adopted}<ul><li>{copy["personal"]}</li><li>{copy["corporate"]}</li>'
            f'<li>{copy["operational"]}</li></ul>{terms}</section>')


def render_continuity_assurance(registry, language):
    """Provide the founding commitment and checked status without the private dossier."""
    copy = CONTINUITY_COPY[language]
    review = registry["authority_review"]
    receipt = registry["financial_authorization"].get("decisions", {}).get("continuity_adoption_id")
    status = copy["assurance_accepted"] if receipt else copy["assurance_pending"]
    facts = (
        (COPY[language]["verified_at"], _utc_timestamp(review["verified_at"])),
        (COPY[language]["valid_until"], _utc_timestamp(review["valid_until"])),
        (COPY[language]["pins"][0], review["review_id"]),
        (copy["charter"], review["continuity"]["charter"]),
    )
    details = "".join(f"<dt>{label}</dt><dd>{escape(value)}</dd>" for label, value in facts)
    return f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>{copy['assurance']}</title><style>{STYLE}</style></head>
<body><main><section><h1>{copy['assurance']}</h1><p>{status}</p>
<p>{copy['assurance_scope']}</p><dl>{details}</dl></section></main></body></html>
"""


def render(registry, language, constitution="", charter=""):
    copy = COPY[language]
    readback = registry["readback"]
    readiness = registry.get("authority_review")
    observation = registry.get("certified_observation")
    signed = registry["financial_authorization"]["checked"]
    hold = copy["verified_hold"] if signed else copy["held"]
    review_summary = ""
    if readiness is not None:
        agreed = copy["decisions_verified"] if signed else copy["review_verified"]
        stamp = _utc_timestamp(readiness["verified_at"])
        expiry = _utc_timestamp(readiness["valid_until"])
        review_summary = (f'<p><strong>{agreed}</strong><br>{copy["verified_at"]} {stamp}<br>'
                          f'{copy["valid_until"]} {expiry}</p>')
    intro = copy["intro"]
    activation = (f'<button type="button" disabled aria-describedby="activation-hold">{copy["activate"]}</button>')
    status = f'<p id="activation-hold">{hold}</p>'
    if observation is not None:
        intro = copy["observation_intro"]
        activation = status = ""
        facts = (
            ("height", observation["checkpoint"]["height"]), ("tip", observation["checkpoint"]["block_id"]),
            ("validators", observation["active_validators"]), ("first_block", observation["first_block"]),
            ("opening_witness_time", _utc_timestamp(observation["opening_witness_time"])),
            ("observed_at", _utc_timestamp(observation["observed_at"])),
            ("verified_at", _utc_timestamp(observation["verified_at"])),
            ("checkpoint_expires", _utc_timestamp(observation["checkpoint_valid_until"])),
        )
        facts_html = "".join(f'<dt>{copy[key]}</dt><dd>{escape(str(value))}</dd>' for key, value in facts)
        review_summary = (f'<section aria-labelledby="observation-title"><h2 id="observation-title">'
                          f'{copy["observation_title"]}</h2><dl>{facts_html}</dl>'
                          f'<a href="observation-anchor.json">{copy["observation_anchor"]}</a></section>')
    rows = []
    for name, label, note in zip(DIMENSIONS, copy["names"], copy["notes"], strict=True):
        result = registry["dimensions"][name]
        state = result["state"]
        if state == "QUALIFIED":
            text = copy["reviewed"]
            note = copy["adopted"] if name == "constitution" else copy["authorized"]
        elif state == "QUALIFYING":
            text = copy["qualifying"]
        else:
            text = copy["partial"] if result["evidence"] else copy["unknown"]
        badge = '<span class="status" data-progress>' if state == "QUALIFYING" else '<span class="status">'
        rows.append(f'<li><h3>{label}</h3>{badge}{text}</span>'
                    f'<p>{note}</p></li>')
    authority = readback.get("founder_authority")
    authority_panel = ""
    accounts = authority["allocation_accounts"] if authority else {}
    if authority:
        title, description, account_label = (
            ("Permanent Founder Authority",
             "Discretionary native governance and institutional spending require effective certified founder approval. "
             "Personal ownership remains separate from this authority.", "Native account")
            if language == "en" else
            ("Autorité constitutionnelle permanente de la fondation",
             "Les décisions discrétionnaires de gouvernance et les dépenses institutionnelles exigent une "
             "autorisation fondatrice certifiée et en vigueur. La propriété personnelle demeure distincte.",
             "Compte natif")
        )
        authority_panel = (
            f'<section aria-labelledby="founder-authority-title"><h3 id="founder-authority-title">{title}</h3>'
            f'<p>{description}</p><p>{escape(authority["identity"])}</p>'
            f'<code>{escape(authority["policy_commitment"])}</code></section>'
        )
        account_header = f'<th scope="col">{account_label}</th>'
    else:
        account_header = ""
    reserve_panel = ""
    if readback.get("reserve_mandates"):
        title, labels, held = (
            ("Constitutional reserve mandates",
             ("Reviewed purpose", "Cumulative limit in atoms", "Per-payment limit in atoms",
              "First block", "Last block", "Approved recipients", "Mandate commitment"),
             "Disbursements held")
            if language == "en" else
            ("Mandats constitutionnels des réserves",
             ("Objet examiné", "Plafond cumulatif en unités atomiques", "Plafond par paiement en unités atomiques",
              "Premier bloc", "Dernier bloc", "Destinataires approuvés", "Empreinte du mandat"),
             "Décaissements suspendus")
        )
        entries = []
        for role, mandate in sorted(readback["reserve_mandates"].items()):
            terms = mandate["terms"]
            values = (terms["purpose"], terms["total_atoms"], terms["per_payment_atoms"], terms["from_height"],
                      terms["through_height"], ", ".join(terms["recipients"]) or held, mandate["id"])
            facts = "".join(f'<dt>{label}</dt><dd>{escape(str(value))}</dd>'
                            for label, value in zip(labels, values, strict=True))
            heading = f'{copy["roles"][role]} · {escape(mandate["account"])}'
            entries.append(f'<details><summary>{heading}</summary><dl>{facts}</dl></details>')
        reserve_panel = f'<section aria-labelledby="mandates-title"><h3 id="mandates-title">{title}</h3>{"".join(entries)}</section>'
    allocations = "".join(
        f'<tr><th scope="row">{label}</th>'
        + (f'<td>{escape(accounts[role])}</td>' if authority else "")
        + f'<td>{int(readback["allocations_atoms"][role]):,}</td></tr>'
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
    exact_terms = f'<details><summary>{copy["terms"]}</summary><pre>{escape(constitution)}</pre></details>' if constitution else ""
    decision_actions = ""
    requests = registry.get("founder_signing_requests")
    if requests:
        links = []
        for decision, request in requests.items():
            payload = b64encode(codec.canonical(request) + b"\n").decode("ascii")
            path = SIGNING_FILES[decision]
            label = CONTINUITY_COPY[language]["download"] if decision == CONTINUITY_DECISION else copy[decision]
            links.append(f'<a class="button" href="data:application/json;base64,{payload}" download="{path}">{label}</a>')
        decision_actions = (f'<section aria-labelledby="decision-title"><h3 id="decision-title">{copy["decision_requests"]}</h3>'
                            f'<p>{copy["decision_instructions"]}</p><div class="actions">{"".join(links)}</div></section>')
    return f"""<!doctype html>
<html lang="{language}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; form-action 'none'; base-uri 'none'">
<title>SOVEREIGN Ω v1.0.0 · {copy['title']}</title><style>{STYLE}</style></head>
<body><header><span class="brand">🌌♾️ SOVEREIGN Ω v1.0.0</span>
<a href="review-{copy['alternate']}.html" hreflang="{copy['alternate']}"
lang="{copy['alternate']}">{copy['language']}</a></header>
<main><section class="hero"><h1>{copy['title']}</h1><p>{intro}</p>
<div class="actions"><a class="button" href="#package">{copy['review']}</a>
{activation}</div>{status}{review_summary}</section>
<section aria-labelledby="readiness"><h2 id="readiness">{copy['readiness']}</h2>
<ul class="grid">{''.join(rows)}</ul></section>
<section id="package" aria-labelledby="package-title"><h2 id="package-title">{copy['package']}</h2>
<p>{copy['supply']} <strong>{supply} {proposal['symbol']}</strong><br>
{copy['precision']} <strong>{proposal['decimals']}</strong><br>
{copy['issuance']} <strong>{proposal['post_genesis_issuance_atoms']} {proposal['symbol']}</strong></p>
<table><caption>{copy['proposal']}</caption><thead><tr>
<th scope="col">{copy['bucket']}</th>{account_header}<th scope="col">{copy['atoms']}</th>
</tr></thead><tbody>{allocations}</tbody><tfoot>
<tr><th scope="row" colspan="{2 if authority else 1}">{copy['total']}</th><td>{total}</td></tr></tfoot></table>
{authority_panel}{reserve_panel}{_continuity_panel(registry, language, charter)}
{exact_terms}{decision_actions}<details><summary>{copy['disclosure']}</summary><dl>{pins}</dl></details>
<a href="review.json">{copy['reports']}</a></section></main>
<footer>{copy['local']}</footer></body></html>
"""


def _retained_text(admission, authority_review, field):
    files = financial_gate.FOUNDING_FILES | pre_genesis_continuity.FILES
    location = admission / "founding-package" / files[field]
    content = read_bounded(location, codec.MAX_BYTES)
    if financial_gate.document_commitment(content) != authority_review["commitments"][field]:
        raise ValueError("The constitutional terms changed after verification")
    return content.decode("utf-8")


def verify_signing_request(genesis, consents, proposal, review, expected_review, topology_path, test_genesis, *,
                           admission, decision, request, repository_release=None, repository_policy_pin=None):
    """Reconstruct the selected unsigned decision from independently authenticated inputs."""
    if admission is None or decision not in SIGNING_FILES:
        raise ValueError("Signing preflight requires an authenticated admission and a selected founder decision")
    package = review_package(
        genesis, consents, proposal, review, expected_review, topology_path, test_genesis,
        admission=admission, repository_release=repository_release, repository_policy_pin=repository_policy_pin,
    )
    expected = package.get("founder_signing_requests", {}).get(decision)
    if expected is None:
        raise ValueError("The verified founding review has no pending signing request for this decision")
    if read_bounded(request, codec.MAX_BYTES) != codec.canonical(expected) + b"\n":
        raise ValueError("Signing request differs from the authenticated founder decision")
    authority_review = package["authority_review"]
    result = {
        "schema": "sovereign.verified-founder-decision-request.v1",
        "request": expected,
        "verified_at": authority_review["verified_at"],
        "genesis_readback": package["readback"],
        "constitution": _retained_text(admission, authority_review, "constitution"),
    }
    if "continuity" in authority_review:
        result["continuity_charter"] = _retained_text(admission, authority_review, pre_genesis_continuity.CHARTER)
    return result


def write_review(output, package, *, admission=None):
    constitution = ""
    charter = ""
    if "authority_review" in package:
        if admission is None:
            raise ValueError("Exporting an authority review requires its retained founding package")
        authority_review = package["authority_review"]
        constitution = _retained_text(admission, authority_review, "constitution")
        if "continuity" in authority_review:
            charter = _retained_text(admission, authority_review, pre_genesis_continuity.CHARTER)
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new review directory")
    with TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "review"
        staging.mkdir()
        wallet.write_json(staging / "review.json", package)
        if "certified_observation" in package:
            wallet.write_json(staging / "observation-anchor.json", package["certified_observation"]["checkpoint"])
        for decision, request in package.get("founder_signing_requests", {}).items():
            wallet.write_json(staging / SIGNING_FILES[decision], request)
        for language in COPY:
            (staging / f"review-{language}.html").write_text(render(package, language, constitution, charter), encoding="utf-8")
            if charter:
                (staging / f"continuity-assurance-{language}.html").write_text(
                    render_continuity_assurance(package, language), encoding="utf-8",
                )
        os.rename(staging, output)


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    for name in ("genesis", "consents", "proposal", "review", "topology", "test-genesis"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--expected-review", required=True)
    parser.add_argument("--admission", type=Path, help="optional authenticated financial review directory")
    parser.add_argument("--repository-release", type=Path, help="independently retained immutable successor release scope")
    parser.add_argument("--publication-policy-pin", help="separately retained native admission policy commitment")
    operation = parser.add_mutually_exclusive_group(required=True)
    operation.add_argument("--output", type=Path, help="directory for the exported bilingual review")
    operation.add_argument("--verify-signing-request", type=Path, help="reconstruct and check a downloaded founder request")
    parser.add_argument("--decision", choices=SIGNING_FILES, help="founder decision selected in the protected environment")
    parser.add_argument("--observation", type=Path, help="public commissioning receipt, witness bundle, policy and seals")
    parser.add_argument("--opening-witness-pin", help="independently retained opening witness policy commitment")
    parser.add_argument("--witness-pin", "--current-witness-pin", help="independently retained current witness policy commitment")
    parser.add_argument("--minimum-height", "--minimum-observation-height", type=int, default=1,
                        help="independently retained certified height floor")
    parser.add_argument("--previous-checkpoint", type=Path, help="independently retained observation anchor")
    args = parser.parse_args(argv)
    if args.verify_signing_request is not None:
        if args.admission is None or args.decision is None:
            parser.error("--verify-signing-request requires --admission and --decision")
        if (any((args.observation, args.opening_witness_pin, args.witness_pin, args.previous_checkpoint))
                or args.minimum_height != 1):
            parser.error("--verify-signing-request cannot be combined with certified observation")
    elif args.decision is not None:
        parser.error("--decision requires --verify-signing-request")
    try:
        repository_release = wallet.read_json(args.repository_release) if args.repository_release is not None else None
        if args.repository_release is not None and repository_release is None:
            raise ValueError("the independently retained repository release must be an object")
        repository_scope = {"repository_release": repository_release, "repository_policy_pin": args.publication_policy_pin}
        founding_inputs = (
            wallet.read_json(args.genesis), wallet.read_json(args.consents), wallet.read_json(args.proposal),
            wallet.read_json(args.review), args.expected_review, args.topology, wallet.read_json(args.test_genesis),
        )
        if args.verify_signing_request is not None:
            verified = verify_signing_request(
                *founding_inputs, admission=args.admission, decision=args.decision, request=args.verify_signing_request,
                **repository_scope,
            )
            print(json.dumps(verified, sort_keys=True))
            return
        package = review_package(
            *founding_inputs,
            admission=args.admission, observation=args.observation, witness_pin=args.witness_pin,
            opening_witness_pin=args.opening_witness_pin,
            minimum_height=args.minimum_height,
            previous_checkpoint=wallet.read_json(args.previous_checkpoint) if args.previous_checkpoint else None,
            **repository_scope,
        )
        write_review(args.output, package, admission=args.admission)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(2, f"{error}\n")
    print(args.output / "review-en.html")


if __name__ == "__main__":
    main()
