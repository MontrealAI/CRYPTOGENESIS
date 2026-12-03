"""The commissioned Civilization Genesis register and its bilingual reading labels."""


def bi(en, fr):
    return {"en": en, "fr": fr}


def numbered(prefix, text):
    return {f"{prefix}-{i:02}": bi(*row.split(" | ", 1))
            for i, row in enumerate(text.strip().splitlines(), 1)}


GATES = numbered("CG", """
A consequential opportunity identified and justified against alternatives. | Une occasion déterminante est identifiée et justifiée face aux solutions de rechange.
A prospectively specified contribution actually funded on-chain. | Une contribution définie à l’avance est effectivement financée sur la chaîne.
Material contribution of intelligence to constructing a useful capability. | L’intelligence apporte une contribution substantielle à la construction d’une capacité utile.
Independently reproducible technical qualification. | La qualification technique est reproductible indépendamment.
Correct, authorized and exactly-once native reward settlement. | La récompense native est réglée correctement, avec autorisation et une seule fois.
Qualified productive capability registered with valid operating rights. | La capacité productive qualifiée est enregistrée avec des droits d’exploitation valides.
Actual useful operation and accepted delivery. | Une exploitation utile a lieu et sa livraison est acceptée.
Complete-cost economic reconciliation and explicitly scoped positive surplus. | Les coûts complets sont rapprochés et un excédent positif est établi dans un périmètre explicite.
Traceable reinvestment into a funded successor mission. | Un réinvestissement traçable finance une mission successeure.
A fresh successor capability actually constructed and operated. | Une nouvelle capacité successeure est effectivement construite et exploitée.
Demonstrated attributable successor benefit against strong alternatives. | Un avantage attribuable au successeur est établi face à des solutions performantes.
Monetary, authorization and settlement invariants preserved. | Les invariants monétaires, d’autorisation et de règlement sont préservés.
Independent replay, interruption recovery and negative controls passed. | La relecture indépendante, la reprise après interruption et les contrôles négatifs réussissent.
Complete reproducible package and bilingual operating documentation. | Le dossier reproductible est complet et sa documentation d’exploitation est bilingue.
""")

DELIVERABLES = numbered("D", """
Integrated production-quality campaign orchestration. | Orchestration intégrée de la campagne de qualité opérationnelle.
The actual intelligent discovery and construction machinery. | Mécanismes effectifs de découverte et de construction par l’intelligence.
Prospective experimental protocols. | Protocoles expérimentaux prospectifs.
Independently implemented acceptance tools. | Outils d’acceptation implémentés indépendamment.
Reproducible productive capability artifacts. | Artéfacts reproductibles de la capacité productive.
Native funded contribution transactions. | Transactions natives finançant la contribution.
Certified reward and refund evidence. | Preuves certifiées des récompenses et des remboursements.
Ω Asset and operating-rights records. | Registres de l’actif Ω et des droits d’exploitation.
Actual productive operation results. | Résultats de l’exploitation productive réelle.
Complete economic and resource accounting. | Comptabilité complète des ressources et de l’économie.
Certified reinvestment provenance. | Provenance certifiée du réinvestissement.
Fresh successor capabilities. | Nouvelles capacités successeures.
Complete comparator and ablation results. | Résultats complets des comparaisons et des ablations.
Authenticated capability and evidence lineage. | Filiation authentifiée des capacités et des preuves.
Negative controls and recovery evidence. | Contrôles négatifs et preuves de reprise.
Executable independent campaign verification. | Vérification indépendante et exécutable de la campagne.
English and French documentation. | Documentation en français et en anglais.
A user-friendly CIVILIZATION GENESIS Ω console. | Console CIVILIZATION GENESIS Ω accessible.
Automated regression and qualification workflows. | Processus automatisés de qualification et de non-régression.
A downloadable, integrity-verifiable evidence package. | Dossier de preuves téléchargeable dont l’intégrité est vérifiable.
""")

SECTIONS = {
    'opportunity': bi('Which opportunity was selected?', 'Quelle occasion a été retenue ?'),
    'mission': bi('What was funded in advance?', 'Quelle mission a été financée à l’avance ?'),
    'construction': bi('What did intelligence contribute?', 'Qu’a construit l’intelligence ?'),
    'qualification': bi('How was the invention checked?', 'Comment l’invention a-t-elle été vérifiée ?'),
    'reward': bi('Who earned the reward, and why?', 'Qui a obtenu la récompense et à quel titre ?'),
    'rights': bi('Who can operate the asset?', 'Qui détient les droits d’exploitation ?'),
    'operations': bi('What useful work was delivered?', 'Quel travail utile a été livré ?'),
    'economy': bi('What cost and value were recorded?', 'Quels coûts et quelle valeur a-t-on constatés ?'),
    'reinvestment': bi('Which proceeds funded the successor?', 'Quel produit a financé le successeur ?'),
    'successor': bi('What did the successor make possible?', 'Qu’a rendu possible le successeur ?'),
    'comparators': bi('How did the alternatives perform?', 'Quels résultats ont donné les solutions de rechange ?'),
    'lineage': bi('How are capabilities and receipts connected?', 'Comment sont reliés les capacités et les reçus ?'),
    'controls': bi('What failed or recovered?', 'Quels échecs et quelles reprises ont été observés ?'),
    'governance': bi('Who controlled each role?', 'Qui contrôlait chaque rôle ?'),
    'archive': bi('How does a second team replay the records?', 'Comment une deuxième équipe peut-elle relire le dossier ?'),
    'chronology': bi('What did the journal record?', 'Quelle chronologie le journal atteste-t-il ?'),
}
LEVELS = {'A': bi('Executed capability', 'Capacité exécutée'),
          'B': bi('Valueless testnet and simulated economy', 'Réseau sans valeur et économie simulée'),
          'C': bi('External productive commerce', 'Commerce productif externe')}
ORIGINS = {'project': bi('Project administration', 'Administration du projet'),
           'separate-process': bi('Separate implementation or process, shared administration', 'Implémentation ou processus distinct, administration commune'),
           'hosted': bi('Hosted execution, project administration', 'Exécution hébergée, administration du projet'),
           'external': bi('Independently administered external party', 'Tiers externe administrativement indépendant'),
           'reference': bi('Historical reference', 'Référence historique')}
VERDICTS = {'external-receipts': bi('Actual external commercial receipts', 'Recettes commerciales externes effectivement encaissées'),
            'independent-organizations': bi('Actual organizational independence', 'Indépendance organisationnelle effective'),
            'recursive-inventor': bi('Recursive improvement of the inventor', 'Amélioration récursive de l’inventeur'),
            'financial-adoption': bi('External financial-system adoption', 'Adoption par un système financier externe'),
            'financial-commissioning': bi('Financial production commissioning', 'Mise en production financière')}
COMPARISONS = {'A': bi('Strong conventional specialist', 'Solution conventionnelle spécialisée'),
               'B': bi('Direct frontier intelligence', 'Intelligence de pointe en accès direct'),
               'C': bi('Integrated construction without inheritance', 'Construction intégrée sans héritage'),
               'D': bi('Integrated construction with inheritance', 'Construction intégrée avec héritage'),
               'E': bi('Improved construction procedure', 'Procédure de construction améliorée'),
               'reuse': bi('Ordinary cached specialist reuse', 'Réutilisation ordinaire du spécialiste avec cache')}
COSTS = {'construction': bi('Construction', 'Construction'), 'failed-attempts': bi('Unsuccessful attempts', 'Tentatives infructueuses'),
         'inference': bi('Inference', 'Inférence'), 'compute': bi('Computation', 'Calcul'), 'verification': bi('Verification', 'Vérification'),
         'maintenance': bi('Maintenance', 'Maintenance'), 'licensing': bi('Licensing', 'Licences'), 'operation': bi('Operations', 'Exploitation'),
         'fees': bi('Native fees', 'Frais natifs'), 'liabilities': bi('Outstanding liabilities', 'Obligations à régler'),
         'receipts': bi('Receipts by economic boundary', 'Encaissements par périmètre économique'), 'reserves': bi('Unrestricted proceeds and reserves', 'Produit disponible et réserves')}
REQUIRED_KINDS = {
    'CG-01': {'discovery'}, 'CG-02': {'protocol', 'native'}, 'CG-03': {'construction', 'evaluation'},
    'CG-04': {'evaluation', 'replay'}, 'CG-05': {'native', 'assurance'}, 'CG-06': {'rights', 'native'},
    'CG-07': {'operation', 'evaluation'}, 'CG-08': {'accounting', 'evaluation'},
    'CG-09': {'accounting', 'native'}, 'CG-10': {'construction', 'operation'}, 'CG-11': {'comparison', 'evaluation'},
    'CG-12': {'native', 'assurance'}, 'CG-13': {'replay', 'controls'}, 'CG-14': {'packaging', 'replay'},
    'external-receipts': {'external-receipt'}, 'independent-organizations': {'independent-authority'},
    'recursive-inventor': {'comparison', 'evaluation'}, 'financial-adoption': {'financial-adoption'},
    'financial-commissioning': {'financial-commissioning'}}
KINDS = frozenset(x for values in REQUIRED_KINDS.values() for x in values) | {'journal', 'reference', 'guide', 'source', 'asset', 'data', 'checkpoint'}
STATUS = {'open': bi('Open', 'Ouvert'), 'partial': bi('Partial', 'Partiel'), 'pass': bi('GO', 'GO'), 'fail': bi('NO-GO', 'NO-GO'),
          'observed': bi('Observed', 'Observé'), 'adverse': bi('Adverse', 'Défavorable'), 'registered': bi('Registered', 'Enregistré'),
          'measured': bi('Measured', 'Mesuré'), 'modeled': bi('Modeled', 'Modélisé'), 'unavailable': bi('Unmeasured', 'Non mesuré'),
          'inapplicable': bi('Outside this boundary', 'Hors de ce périmètre'), 'limited': bi('Limited', 'Limité')}
LEVEL_SCOPE = {'proposal': bi('Proposal source', 'Source proposée'), 'canonical': bi('Canonical source', 'Source canonique'),
               'issued': bi('Issued source', 'Source publiée'), 'working': bi('Working source', 'Source de travail')}
STANDARD = {'edition2-register': ('ad79c7dfef1960e268f6ed795fd8d7176e0c3a1c8b1314abf02d8b655d22d426', 35426),
            'edition2-spec': ('9e2166c04c40e4ce0770c85e144aa2867433d05911c0e74fff9462c494837870', 229964)}
SCHEMA = 'civilization.console.v1'
