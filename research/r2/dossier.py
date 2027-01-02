"""Regenerate a private R2 review dossier from the two retained inputs. No authority."""
import csv
from contacts import ROUTES
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'research/genesis_test/constitutional_testnet'
EV = ROOT / 'qualification/v888_evidence'
PDF = 'c825ce45b91ecde2a7eabbdee02a512c97d2f7afe7fef103a2ad0f0a96bb8308'
AUDIT = '848c78515f0623c80cf5778d623bb09f933df20537071e38d5fe3c9a87b38afa'
RC = 'fa789dee485b28bae622d702909f6737d8097bb3'
NETWORK = 'SOVEREIGN Ω v8.8.8 — CONSTITUTIONAL TESTNET'
FIELDS = """network genesis installed_builds target_build dependencies configuration source
operator authority consent custody window_utc method threshold result exceptions artifacts
reviewer independence conflicts review_commitment expiry decision previous_decision""".split()
TESTS = """genesis_ceremony monetary_audit founder_authority chartered_recovery
cryptographic_continuity_status crypto native_authority_recovery history
custody history_renewal network_recovery @test_placement
wallet_package_identity chartered_finality network_recovery #test_native_ipfs
#test_browser_gate #test_browser_gate #test_recovered_wallet participant_edition
@test_receipt_stream @test_pinned_replay #test_profile @test_continuity
frontier_capture_productive productive_completion tokenogenesis_productive
public_economic_authority productive_frontier""".split()
FR = """Reconstituer les cinq allocations à neuf décimales
Conserver le milliard de TEST sans émission
Refuser les décisions sans mandat
Préserver les obligations lors de la succession
Changer de vérificateur sous le régime précédent
Refuser une politique retirée pour tout nouvel acte
Suspendre, contenir et reprendre dans les délais
Vérifier chaque reçu selon sa politique historique
Restaurer les données et retirer l’ancien accès
Observer les renouvellements sans les deux ordinateurs du fondateur
Remplacer un hôte et rapprocher les journaux
Tester les deux arrêts, le nettoyage et les coûts
Vérifier l’origine et l’installation neuve
Distinguer le quorum de finalité des votes
Vérifier la reprise après partition
Restaurer l’historique sans la passerelle
Effectuer le parcours anglais complet par HTTPS
Effectuer le parcours français complet par HTTPS
Récupérer le portefeuille et les reçus sur un autre appareil
Perdre la réponse et confirmer un seul effet
Rapprocher reçu natif, soldes et frais
Vérifier dans un autre navigateur et en mode natif
Refuser les autres réseaux et leurs identités
Revérifier après mise à niveau et remplacement
Préenregistrer le travail, le seuil et le comparateur
Mesurer les résultats acceptés indépendamment
Inclure énergie, calcul, matières, travail et échecs
Attester les droits et le pouvoir de réinvestir
Reproduire et publier les incertitudes et échecs""".splitlines()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def test_path(name):
    if name.startswith('@'):
        return 'qualification/v888_evidence/' + name[1:] + '.py'
    if name.startswith('#'):
        return str(BASE.relative_to(ROOT)) + '/' + name[1:] + '.py'
    return 'tests/test_' + name + '.py'


def build(pdf, archive):
    check(sha(pdf) == PDF and sha(archive) == AUDIT, 'wrong R2 inputs')
    z = zipfile.ZipFile(io.BytesIO(archive))
    def read(name):
        return z.read(name).decode('utf-8-sig')
    def rows(name):
        return list(csv.DictReader(io.StringIO(read(name))))
    register = BASE / 'constitution-parity-register.json'
    check(register.read_bytes() == z.read(register.name), 'rebaseline register')
    reg = json.loads(register.read_bytes())
    check((BASE/'profile.json').read_bytes() == z.read('profile.json'), 'profile drift')
    for name, pin in reg['reference_sha256'].items():
        check(sha(z.read('base-v333.pdf' if name.endswith('.pdf') else name)) == pin, name)
    profile = json.loads(read('profile.json'))
    amounts = {k:v*10**14 for k,v in profile['allocation_basis_points'].items()}
    check(sum(amounts.values()) == 10**18 and profile['post_opening_issuance_atoms']=='0', 'supply')
    check(sha((EV/'constitutional_records.py').read_bytes()) ==
          '1d17808ced992b3d4b514227927cfb55ea12ad910437c93fd7f60c30d935859f','review rule drift')
    rules = dict(re.findall(r"@rule\('([^']+)'\)\s+def (\w+)", (EV/'constitutional_records.py').read_text()))
    groups = reg['article_acceptance_groups']
    matrix = []
    for entry, audit, review in zip(reg['clauses']+reg['schedules'], rows('clause-audit.csv'),
                                    rows('review.csv'), strict=True):
        key = entry['id']
        check(key == audit['ID'] == review['id'] and
              entry['section_sha256'] == review['section_sha256'] ==
              sha(audit['source_text'].encode()), key)
        group = groups.get(key.split('.')[0], {})
        cases = [int(x) for x in review['proposed_cases'].split(',') if x.strip()]
        matrix.append(dict(entry, page=int(review['candidate_page']), requirement=audit['source_text'],
            control=audit['control_to_preserve'], cases=cases, link=review['link_type'],
            authority='supporting only' if key.startswith('A') else
            'Charter candidate' if key.startswith('D') else 'Constitution candidate',
            review_route=ROUTES.get(key.split('.')[0],'Supporting schedule only, consult operative authority'),
            rehearsal=('clocks.py' if key in {'9.10','18.1','18.5','D6.7'} else
                       'procedure.py' if key.startswith('18.') else None),
            boundary=group.get('evidence_scope','supporting review'),
            gap=group.get('required_rehearsal_or_review',audit['control_to_preserve']),
            historical_tests=group.get('historical_stock_test_sources_not_current_pass',[]),
            offline_check=('qualification/v888_evidence/constitutional_records.py:'+rules[key]
                           if key in rules else None),
            status='HOLD', independent_disposition=None, evidence=[]))
    lines = read('supplement.md').splitlines()
    def section(a,b):
        content = '\n'.join(lines[a-1:b]).strip()
        return dict(lines=[a,b], text=content, sha256=sha(content.encode()), status='HOLD',
                    evidence=[], independent_disposition=None)
    q = {}
    for i,(a,b,start,end) in enumerate([(3,16,3,4),(17,38,1,2),(39,52,1,29),
            (53,60,5,8),(61,66,5,8),(67,76,9,16),(77,80,17,24),
            (81,88,25,28),(89,92,25,29),(93,94,1,29)],1):
        q['Q'+str(i)] = dict(section(a,b), cases=list(range(start,end+1)),
            gap='No admitted mandate, exact live evidence and independent disposition')
    apps = {str(p):section(n,n+13) for p,n in enumerate(range(153,222,14),76)}
    cases = []
    for n,(row,test,fr) in enumerate(zip(rows('cases.csv'),TESTS,FR,strict=True),1):
        check(int(row['case'])==n and row['gate'] in lines[92+2*n] and
              row['minimum'] in lines[92+2*n],row['gate'])
        cases.append(dict(number=n, gate=row['gate'], minimum=row['minimum'], fr=fr,
            references=row['proposed_references'], candidate_test=test_path(test),
            status='HOLD', gap='No authenticated installation and independent case receipt',
            observation=dict.fromkeys(FIELDS), invalidators=['software','authority','custody',
            'workload','dependencies','assumptions','expiry']))
    check(len(matrix)==168 and len(cases)==29 and len({r['id'] for r in matrix})==168,'coverage')
    return dict(review_pdf=PDF, archive=AUDIT, archive_pdf=sha(z.read('Constitution-Omega-v8.8.8-Reconciled.pdf')),
        supplement=sha(z.read('supplement.md')), reference=reg['reference_revision'],
        sources=reg['reference_sha256'], rules_sha256=sha((EV/'constitutional_records.py').read_bytes()), candidate=RC, proposed_network=NETWORK,
        isolated_profile_atoms={k:str(v) for k,v in amounts.items()}, matrix=matrix,
        supplement_review=q, applications=apps, cases=cases, q10='HOLD', authority=None,
        adverse=['#188/8139589979 missing live evidence','#404 three-provider capture. #406 bounded model passes at 150, fails at 153 (#188/8139922272)',
                 'evolution_transitions.EDGES fixed paths alone cannot prove 18.13'])


if __name__ == '__main__':
    pdf, audit, out = map(Path,sys.argv[1:])
    result = build(pdf.read_bytes(),audit.read_bytes())
    out.mkdir(exist_ok=False)
    (out/'matrix.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    from register_view import render
    (out/'register.html').write_text(render(result))
