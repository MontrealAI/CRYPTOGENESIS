"""Publish the verified COMMITTEE Ω research milestones (public aggregates only)."""
from html import escape
from json import dumps

EVIDENCE = "https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8246866345"
REGISTRY = "https://github.com/MontrealAI/CRYPTOGENESIS/blob/4b1af45ec20cc94cff04c0de68ac9821e7a9cf76/research/r318_mixed_lab/BULK-GROUP-REGISTRY.md"
PROOFS = "https://github.com/MontrealAI/CRYPTOGENESIS/blob/fed53947f115d4440f010075142108396961b727/research/r318_mixed_lab/GROUP-DICTIONARY-PROOF.md"
PEERS = "https://github.com/MontrealAI/CRYPTOGENESIS/blob/67e64344f2973252bd5788eff3bc1b4aeb7d90c2/research/r318_mixed_lab/COMMITTEE-TWENTY-PEER.md"
STATIC=("committee.html","committee-fr.html","committee-evidence.json")
AGGREGATE={
    "schema":"sovereign-committee-public-milestone/1",
    "status":"distinct-verified-research-fixtures",
    "constitutional_revision":"R3.18",
    "constitutional_disposition":"proposed-unchanged",
    "full_operational_cases_hold":163,
    "synthetic_registry":{
        "records":1000000,"operator_labels":100000,
        "all_global_inner_outer_roots_verified":True,
        "real_enrolled_population":False,"evidence_url":REGISTRY,
    },
    "proof_encoding":{
        "selected_seats":[20,64,128],
        "prior_compact_bytes":[138511,445436,899248],
        "dictionary_bytes":[123987,362496,703007],
        "selected_records_independently_checked":636,"paths_independently_checked":1908,
        "adverse_encodings_refused":90,"evidence_url":PROOFS,
    },
    "peer_fixture":{
        "direct_prefix_blocks":36,"peer_round_heights":[37,38],"local_processes":20,
        "quorum":14,"stopped_processes":6,"final_responsive_processes":14,
        "native_blocks":38,"signature_components_checked":966,"altered_signatures_refused":966,
        "peer_seals_independently_checked":34,"status_readbacks":54,
        "complete_round_seal_bytes":[1201320,1201305],"evidence_url":PEERS,
    },
    "threshold_fixture":{
        "direct_prefix_blocks":36,"peer_round_heights":[37,38],"local_processes":20,
        "quorum":14,"temporarily_responsive":13,"restored_responsive":14,
        "observed_hold_milliseconds":10226,"additional_stable_observation_milliseconds":2000,
        "same_process_resumed":True,"original_payment_settled_exactly_once":True,
        "actual_partial_prevote_signature_components":26,"all_signature_components_checked":990,
        "altered_signatures_refused":990,"peer_seals_independently_checked":28,
        "status_readbacks":62,"native_blocks":38,"evidence_url":EVIDENCE,
    },
    "conserved_TEST_per_native_fixture":1000000000,
    "independent_field_custody":False,"live_network":False,"real_SOV":False,
    "production_qualified":False,"incremental_expenditure_CAD":0,
    "scope":"Distinct synthetic registry and common-administration local native TEST fixtures; no live million-node population, independent remote operators, optimal universal committee sizing, field liveness or financial activation.",
}
def route(lang):
    return "committee.html" if lang=="en" else "committee-fr.html"

def page(lang):
    en=lang=="en";tr=lambda a,b:a if en else b;esc=lambda x:escape(str(x),quote=True)
    home=tr("index.html","fr.html");other=route(tr("fr","en"))
    def metric(n,label):
        return f'<div class="metric"><strong>{esc(n)}</strong><span>{esc(label)}</span></div>'
    metrics="".join((metric(tr("1,000,000","1 000 000"),tr("Synthetic registry records","Enregistrements synthétiques")),
                     metric("20",tr("Actual local peer processes","Processus homologues locaux réels")),
                     metric("14",tr("Required native quorum","Quorum natif requis")),
                     metric("13 → 14",tr("Observed hold → recovery","Suspension → reprise observées"))))
    policy="default-src 'none'; img-src 'self'; style-src 'self'; script-src 'none'; base-uri 'none'; object-src 'none'; form-action 'none'"
    desc=tr("COMMITTEE Ω: one million synthetic registry records, twenty actual local peer processes, fourteen-signature quorum and observed same-process recovery.","COMMITTEE Ω : un million d’enregistrements synthétiques, vingt processus homologues locaux réels, un quorum de quatorze et une reprise par le même processus.")
    return f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="description" content="{esc(desc)}"><meta http-equiv="Content-Security-Policy" content="{policy}"><link rel="stylesheet" href="governance.css"><title>SOVEREIGN Ω | COMMITTEE Ω</title></head><body>
<a class="skip" href="#main">{tr("Skip to content","Aller au contenu")}</a><nav aria-label="{tr("Main navigation","Navigation principale")}"><a class="brand" href="../{home}">🌌♾️ SOVEREIGN Ω</a><div class="navlinks"><a href="{home}">{tr("The Art of Governance ∞","L’art de gouverner ∞")}</a><a href="../constitution/{home}">Constitution Ω</a><a href="{other}" hreflang="{tr("fr","en")}">{tr("Français ↗","English ↗")}</a></div></nav>
<main id="main"><section class="section"><p class="eyebrow">SOVEREIGN Ω · v8.8.8 ∞ · {tr("Verified research milestone","Jalon de recherche vérifié")}</p><h1>COMMITTEE Ω</h1><p class="sub">{tr("Grow the network. Not every decision’s voting burden.","Accroître le réseau sans alourdir chaque décision.")}</p><p>{tr("A large pool of eligible validators need not vote on every transaction. A lawfully selected committee can certify the next block under its own quorum. The necessary committee size depends on security assumptions, not just population.","Un vaste registre de validateurs admissibles n’a pas à voter sur chaque transaction. Un comité sélectionné conformément aux règles peut certifier le prochain bloc selon son propre quorum. La taille nécessaire du comité dépend des hypothèses de sécurité, et non du seul effectif du réseau.")}</p><div class="metrics">{metrics}</div><div class="actions"><a class="button primary" href="#threshold">{tr("See what happens at the threshold","Comprendre le seuil")} →</a><a class="button" href="{EVIDENCE}">{tr("Public verification record","Registre public de vérification")} ↗</a></div></section>
<aside class="status"><strong>{tr("RESEARCH TEST · 163 HOLD","ESSAI DE RECHERCHE · 163 EN ATTENTE")}</strong><span>{tr("The million-record registry is synthetic. The twenty processes were real local TEST processes under common administration, not twenty independent operators. No live network or real SOV activation follows.","Le registre d’un million d’enregistrements est synthétique. Les vingt processus étaient des processus TEST locaux réels sous administration commune, et non vingt exploitants indépendants. Il n’en découle aucune mise en service réelle ni activation de SOV.")}</span></aside>
<section class="section" id="registry"><p class="eyebrow">{tr("01 · Eligibility is not the voting committee","01 · L’admissibilité ne se confond pas avec le comité votant")}</p><h2>{tr("A million records do not require a million votes.","Un million d’enregistrements n’exigent pas un million de votes.")}</h2><p>{tr("The full counted registry was constructed and independently reconstructed for 1,000,000 synthetic records and 100,000 synthetic operator labels. The authenticated proof selects the specified committee from the committed registry root without sending every record.","Le registre intégral à effectifs engagés a été construit puis reconstruit indépendamment pour 1 000 000 d’enregistrements et 100 000 identifiants d’exploitants synthétiques. La preuve authentifiée sélectionne le comité prescrit à partir de la racine engagée du registre, sans transmettre tous les enregistrements.")}</p><p>{tr("Proofs for 20, 64 and 128 seats were verified. A lossless dictionary encoding reduced the 128-seat proof from 899,248 to 703,007 bytes (21.82%) without deleting any authenticated path. A full 128-seat round certificate remains unqualified.","Les preuves de sélection de 20, 64 et 128 sièges ont été vérifiées. Un encodage par dictionnaire sans perte a réduit la preuve de 128 sièges de 899 248 à 703 007 octets (21,82 %), sans supprimer aucun chemin authentifié. Le certificat intégral d’un tour de 128 sièges reste à qualifier.")}</p><div class="actions"><a class="button" href="{REGISTRY}">{tr("Registry evidence","Preuves du registre")} ↗</a><a class="button" href="{PROOFS}">{tr("Lossless proof evidence","Preuves de l’encodage sans perte")} ↗</a></div></section>
<section class="section" id="threshold"><p class="eyebrow">{tr("02 · The actual local peer experiment","02 · L’essai réel de processus homologues locaux")}</p><h2>{tr("Twenty selected. Fourteen needed.","Vingt sélectionnés. Quatorze requis.")}</h2><div class="decision-grid"><div class="decision"><strong>20 → 14</strong><p>{tr("Six local processes stopped. The remaining fourteen produced the next native payment certificate.","Six processus locaux ont été arrêtés. Les quatorze restants ont produit le certificat natif du paiement suivant.")}</p></div><div class="decision"><strong>13 / 20</strong><p>{tr("A seventh process was suspended in a distinct experiment. Thirteen actual signed prevotes did not form a quorum; the native state stayed unchanged.","Dans un essai distinct, un septième processus a été suspendu. Treize prévotes authentiquement signés n’ont pas constitué le quorum ; l’état natif est demeuré inchangé.")}</p></div><div class="decision"><strong>14 / 20</strong><p>{tr("That exact process resumed. The unchanged original signed payment was certified once; a duplicate attempt was refused.","Ce même processus a repris son activité. Le paiement signé original, inchangé, a été certifié une seule fois ; une tentative de répétition a été refusée.")}</p></div></div><p>{tr("Independent verification replayed all 38 native blocks of the threshold experiment, examined 990 authentic signature components and refused 990 modified ones. Twenty separate local native Store processes had replayed the same 36-block certified prefix; the final two blocks were produced by the actual peer rounds.","La vérification indépendante a relu les 38 blocs natifs de l’essai de seuil, vérifié 990 composantes de signature authentiques et rejeté les 990 composantes altérées. Vingt processus locaux distincts de stockage natif avaient relu le même préfixe certifié de 36 blocs ; les deux derniers blocs ont été produits par les tours réels des processus homologues.")}</p><p class="note">{tr("The 13-of-20 hold was observed in this local fixture. It is not an absolute timing or Byzantine liveness guarantee.","La suspension à 13 sur 20 a été observée dans cet environnement d’essai local. Elle ne constitue ni garantie absolue de délai ni preuve générale de vivacité byzantine.")}</p><div class="actions"><a class="button" href="{PEERS}">{tr("Twenty-process evidence","Preuves des vingt processus")} ↗</a><a class="button primary" href="{EVIDENCE}">{tr("Hold and exact recovery evidence","Preuves de suspension et de reprise exacte")} ↗</a><a class="button" href="committee-evidence.json" download>{tr("Public aggregate JSON","Agrégat public JSON")} ↓</a></div></section>
<section class="section" id="limits"><p class="eyebrow">{tr("03 · Qualification boundaries","03 · Limites de qualification")}</p><h2>{tr("Efficiency with evidence, not assumptions.","L’efficacité par la preuve, non par l’hypothèse.")}</h2><div class="legend"><div><strong>{tr("Separate research fixtures","Environnements de recherche distincts")}</strong><p>{tr("The synthetic million-record experiment and the local twenty-process signed histories are distinct. Neither represents a deployed million-validator blockchain.","L’essai synthétique d’un million d’enregistrements et les historiques signés de vingt processus locaux sont distincts. Aucun ne représente une blockchain déployée d’un million de validateurs.")}</p></div><div><strong>{tr("Committee sizing","Dimensionnement des comités")}</strong><p>{tr("Twenty worked for this tested cohort. Whether it is adequate for a large network depends on independent operator identities, malicious influence, availability and the risk budget.","Vingt a suffi pour ce groupe d’essai. L’adéquation à un vaste réseau dépend de l’indépendance des exploitants, de l’influence malveillante, de la disponibilité et du niveau de risque accepté.")}</p></div><div><strong>{tr("No change to constitutional status","Aucun changement de statut constitutionnel")}</strong><p>{tr("One billion TEST conserved in each native fixture. All 163 operational cases remain HOLD. No constitutional adoption, live production readiness or real SOV activation. C$0 incremental expenditure.","Un milliard de TEST conservé dans chaque environnement natif d’essai. Les 163 cas opérationnels demeurent en attente. Aucune adoption constitutionnelle, qualification de production réelle ni activation de SOV. Aucune dépense supplémentaire (0 $ CA).")}</p></div></div><div class="actions"><a class="button" href="{home}">{tr("Explore the governance companion","Explorer le compagnon de gouvernance")}</a><a class="button" href="../constitution/{home}">{tr("Read the proposed Constitution","Lire le projet de Constitution")}</a></div></section></main>
<footer class="footer"><strong>🌌♾️ {tr("One Genesis. One Constitution. Infinite Evolution.","Une seule Genèse. Une seule Constitution. Une évolution infinie.")}</strong><p class="small">{tr("Public documentary research, not an operational grant of authority.","Recherche documentaire publique, sans attribution de compétence opérationnelle.")}</p></footer></body></html>'''.encode("utf-8")

def publish():
    return {route("en"):page("en"),route("fr"):page("fr"),"committee-evidence.json":(dumps(AGGREGATE,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode("utf-8")}
