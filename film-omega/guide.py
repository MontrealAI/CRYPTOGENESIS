from pathlib import Path as P
from collections import Counter
import json,csv, re, itertools,html
from sound import stamp
chapters=[0,18,36,54,85,103,121,139,157,182,200,218,236,254,275]
labels=['The unlit window|La fenêtre éteinte','Who decides?|Qui décide ?','The Founder|Le Fondateur','The offer|L’offre','A better way to invent|Mieux inventer','The lamp that failed|La lampe qui s’éteint','Across the rain|Sous la pluie','After the storm|Après l’orage','What the bridge earned|Ce que le pont a rapporté','Two separate worlds|Deux mondes distincts','Changing the rules|Changer les règles','Heat at the frontier|Les limites de la chaleur','The scale of a star|À l’échelle d’une étoile','The view from inside|De l’autre côté de la vitre']
notes=[
'Pip can count the windows. A dark one could mean a burnt-out lamp. It could also mean someone chose darkness.|Pip sait compter les fenêtres. Une fenêtre sombre peut signaler une panne. Elle peut aussi témoigner d’un choix.',
'AXIOM Ω. A straight railway would pass through a tree. Who can decide its fate? AURARCHY Ω gives names to eight missions. A mission gives no one a vote.|AXIOM Ω. En ligne droite, le chemin de fer passerait par un arbre. Qui peut décider de son sort ? AURARCHY Ω nomme huit missions. Une mission ne confère aucun droit de vote.',
'Vincent Boucher sets the initial strategic direction. Appointments and delegation can follow in stages. The separate founding governance mandate has limits and an end. The hourglass refers to that mandate, not the Founder’s strategic office.|Vincent Boucher fixe l’orientation stratégique initiale. Les nominations et les délégations peuvent se faire par étapes. Le sablier représente la durée limitée du mandat distinct de gouvernance initiale. Il ne vise pas la fonction stratégique du Fondateur.',
'CONCORD Ω. Mira lends her mirror for one night. It still belongs to her. Pip offers the butterfly a valley. She turns away. Only after Pip changes course does she show him what was inside the tree.|CONCORD Ω. Mira prête son miroir pour une nuit. Il reste à elle. Pip offre une vallée au papillon, qui se détourne. C’est seulement après avoir accepté le détour que Pip découvre ce que renfermait l’arbre.',
'NOESIS Ω. Pip invents a tool for making mirrors. Test the tool on an unfamiliar bridge. Learning to do more gives it no additional authority.|NOESIS Ω. Pip invente un outil pour fabriquer des miroirs. On le met à l’épreuve sur un pont inconnu. Apprendre à faire davantage ne lui donne aucun pouvoir supplémentaire.',
'VERITAS Ω. Keep failures in the record. Mira repeats the test. Look at the far lamp and the position of the lever. The inventor cannot be the only judge.|VERITAS Ω. On conserve aussi la trace des échecs. Mira reprend l’essai. Observez la lampe éloignée et le levier. L’inventeur ne peut être seul juge.',
'PRAXIS Ω. The Founder governs. SOVEREIGN Ω operates autonomously within legitimate authority. At the red signal one route stops. A train keeps moving on another line.|PRAXIS Ω. Le Fondateur gouverne. SOVEREIGN Ω agit de façon autonome dans les limites de ses pouvoirs légitimes. Le signal rouge bloque une voie. Sur l’autre, un train poursuit sa route.',
'AEON Ω. Losing a key leaves ownership intact. Lawful recovery requires independent checks, the same history and continued post-quantum protection. The vault is a metaphor. A repaired roster alone proves neither quorum nor authority.|AEON Ω. La perte d’une clé ne change rien à la propriété. Un rétablissement légitime exige des contrôles indépendants, la continuité de l’historique et le maintien des protections postquantiques. Le coffre est une métaphore. Reconstituer un effectif ne suffit à établir ni le quorum ni le pouvoir d’agir.',
'PLENUM Ω. The train arrives with peaches. Count delivered, accepted work, meet the obligations, obtain authority for reinvestment and return the borrowed mirror.|PLENUM Ω. Le train arrive chargé de pêches. On compte le travail livré et accepté, on s’acquitte de ses obligations, on obtient l’autorisation de réinvestir et on rend le miroir.',
'TEST has no monetary value and no conversion right. Financial Genesis would create 1,000,000,000 SOV once. The Founder’s personal 52,200,000 SOV would remain distinct from the four reserves. The five chests are symbolic. Their sizes do not encode allocations.|Les unités TEST sont sans valeur monétaire et ne donnent aucun droit de conversion. La Genèse financière créerait une seule fois un milliard de SOV. Les 52 200 000 SOV personnels du Fondateur resteraient distincts des quatre réserves. La taille des cinq coffres est symbolique.',
'A machine can suggest a change. The existing rules govern the authority, evidence and consents required. An improved tool cannot amend its own mandate by itself.|Une machine peut proposer une modification. Les règles en vigueur déterminent les pouvoirs, les preuves et les consentements nécessaires. Un outil perfectionné ne peut modifier de sa propre initiative son mandat.',
'HORIZON Ω. What stops a much larger mirror? Heat. Try a small one first, measure useful output after losses and count the environmental cost.|HORIZON Ω. Qu’est-ce qui limite la taille du miroir ? La chaleur. On commence à petite échelle, on mesure l’énergie utile après les pertes et on tient compte du coût environnemental.',
'A civilization might dream of collecting a star’s energy. Look for the same star in one drop of dew. The three chrysalises have opened.|Une civilisation pourrait rêver de capter l’énergie d’une étoile. Retrouvez cette étoile dans une goutte de rosée. Les trois chrysalides se sont ouvertes.',
'The dark window gives the family its view of the stars. The pen stays capped. R3.18 is presented as an unsigned proposal. No adoption, Financial Genesis or operational acceptance is implied.|De la fenêtre restée sombre, la famille voit les étoiles. Le stylo reste fermé. La version R3.18 est présentée comme un projet non signé. Le film ne vaut ni adoption, ni Genèse financière, ni acceptation opérationnelle.'
]
def mm(t):return f'{t//60:02d}:{t%60:02d}'
def makeguide(out):
    rows=list(csv.DictReader(P('edition/map-source.csv').open(encoding='utf-8-sig')))
    assert len(rows)==len({r['ID'] for r in rows})==434
    assert Counter(r['Group'] for r in rows)==dict(Clause=210,Assurance=34,Case=163,TESTNET=27)
    for r in rows:
        k=int(r['Film chapter'])-1
        assert 0<=k<14
        assert r['Group']!='Case' or r['Status of case']=='HOLD'
        assert 1<=int(r['Source folio'])<=239 and 1<=int(r['Illustrated page'])<=288
        for lang,col in [('en','Reader EN'),('fr','Lecteur FR')]:
            assert r[col].endswith('#'+lang+'/'+r['ID']),(r['ID'],r[col])
        r['In']=mm(chapters[k]);r['Out exclusive']=mm(chapters[k+1]);r['Scene EN'],r['Scène FR']=labels[k].split('|')
    with (out/'Index-R318.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    guide='# The Detour  ·  Le Détour\n\n**CONSTITUTION Ω v8.8.8 ∞   /   R3.18**   ·   04:35  ·  24 fps  ·  UHD\n\n'
    for lang in [0,1]:
        info=';FFMETADATA1\n'
        guide+=['## Chapter guide\n\nThe index assigns each provision to its closest theme. A chapter can illustrate a principle without dramatizing each associated case. Reader targets assume a separate copy of the R3.18 bilingual reader. All 163 case dispositions remain **HOLD**.\n\n','## Guide des chapitres\n\nL’index associe chaque disposition au thème le plus proche. Un chapitre peut illustrer un principe sans mettre en scène chaque cas associé. Les renvois supposent une copie distincte de l’édition bilingue R3.18. Les 163 cas demeurent en attente (**HOLD**).\n\n'][lang]
        for k,l in enumerate(labels):
            title=l.split('|')[lang]
            guide+=f"### {mm(chapters[k])}　{title}\n\n{notes[k].split('|')[lang]}\n\n"
            info+=f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={1000*chapters[k]}\nEND={1000*chapters[k+1]}\ntitle={title}\n'
        P(['work/en.meta','work/fr.meta'][lang]).write_text(info)
    (out/'Chapters.md').write_text(guide+'[Index · 434](Index-R318.csv)\n')
    print('Guide and map | 434 rows | 163 HOLD')
