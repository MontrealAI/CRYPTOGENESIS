"""Build the six-page bilingual field guide with ReportLab and DejaVu fonts."""

from pathlib import Path
from xml.sax.saxutils import escape
import json

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "explorer" / "worldwide-operator-field-guide.pdf"
release = json.loads((ROOT / "docs/worldwide/field-guide-release.json").read_bytes())
repo = "https://github.com/MontrealAI/CRYPTOGENESIS"
base = Path("/usr/share/fonts/truetype/dejavu")
for name, file in [
    ("Sans", "DejaVuSans.ttf"),
    ("Bold", "DejaVuSans-Bold.ttf"),
    ("Serif", "DejaVuSerif.ttf"),
    ("Mono", "DejaVuSansMono.ttf"),
]:
    pdfmetrics.registerFont(TTFont(name, str(base / file)))
W, H = A4
edge = 45
width = W - 2 * edge
purple, ink, gray, gold = map(HexColor, ["#312643", "#1c2029", "#48515e", "#b29659"])
canvas = Canvas(str(OUT), pagesize=A4, pageCompression=1, invariant=1)
canvas.setTitle("SOVEREIGN Ω | Operator field guide / Guide pratique")
canvas.setAuthor("MONTREAL.AI · QUÉBEC.AI")
active_lang = ""


def style(name, font, size, leading, color):
    return ParagraphStyle(
        name,
        fontName=font,
        fontSize=size,
        leading=leading,
        textColor=color,
        allowWidows=0,
        allowOrphans=0,
    )


styles = {
    "title": style("Title", "Serif", 25, 32, purple),
    "lead": style("Lead", "Sans", 11, 16, ink),
    "body": style("Body", "Sans", 10, 14.5, ink),
    "sub": style("Sub", "Bold", 12.3, 16.5, purple),
    "small": style("Small", "Sans", 9, 13, gray),
}


def paragraph(y, s, role="body", pad=7):
    p = Paragraph(escape(s), styles[role])
    _, h = p.wrap(width, 720)
    p.drawOn(canvas, edge, y - h)
    return y - h - pad


def group(y, heading, text):
    return paragraph(paragraph(y - 5, heading, "sub", 3), text)


def codeblock(y, lines):
    size = 8.35
    assert all(
        pdfmetrics.stringWidth(line, "Mono", size) <= width - 22 for line in lines
    ), lines
    height = len(lines) * 13 + 14
    canvas.setFillColor(HexColor("#f1f1f6"))
    canvas.roundRect(edge, y - height, width, height, 5, fill=1, stroke=0)
    canvas.setFont("Mono", size)
    canvas.setFillColor(ink)
    for i, line in enumerate(lines):
        canvas.drawString(edge + 11, y - 15 - 13 * i, line)
    return y - height - 10


def heading(index, lang, topic, lead):
    global active_lang
    active_lang = lang
    canvas.setFillColor(purple)
    canvas.rect(0, H - 58, W, 58, fill=1, stroke=0)
    canvas.setFillColor(HexColor("#f5f1e7"))
    canvas.setFont("Bold", 10)
    canvas.drawString(edge, H - 34, "SOVEREIGN Ω  /  CRYPTOGENESIS Ω")
    canvas.setFont("Sans", 9)
    canvas.drawRightString(W - edge, H - 34, "MONTREAL.AI  ·  QUÉBEC.AI")
    canvas.setFillColor(gold)
    canvas.rect(0, H - 61, W, 3, fill=1, stroke=0)
    canvas.setFillColor(gray)
    canvas.setFont("Bold", 9)
    canvas.drawString(
        edge,
        H - 89,
        "OPERATOR FIELD GUIDE   /   ENGLISH"
        if lang == "en"
        else "GUIDE PRATIQUE   /   FRANÇAIS",
    )
    y = paragraph(H - 103, topic, "title", 9)
    return paragraph(y, lead, "lead", 10)


def end(y, label, url):
    assert y > 86, (active_lang, label, y)
    fields = [
        ("Site and enrolled role", "Site et rôle inscrit"),
        ("Approved release and custody record", "Version approuvée et pièce de garde"),
        (
            "Protected pre-interruption checkpoint",
            "Point de contrôle protégé avant interruption",
        ),
        (
            "Authenticated restart / catch-up times",
            "Heures de reprise authentifiée / rattrapage",
        ),
        (
            "Quiescent scope and baseline digest",
            "Périmètre figé et empreinte de référence",
        ),
        ("Reviewer and reconciliation receipt", "Responsable et reçu du rapprochement"),
    ]
    start = 2 * ((canvas.getPageNumber() - 1) % 3)
    for pos, (english, french) in enumerate(fields[start : start + 2]):
        at = min(y - 7, 166) - pos * 34
        assert at > 79
        canvas.setFont("Sans", 8.5)
        canvas.setFillColor(gray)
        canvas.drawString(edge, at, english if active_lang == "en" else french)
        canvas.setStrokeColor(HexColor("#c5c4cc"))
        canvas.line(edge, at - 15, W - edge, at - 15)
    line_y = 58
    canvas.setStrokeColor(HexColor("#d6d4da"))
    canvas.line(edge, line_y, W - edge, line_y)
    canvas.setFont("Sans", 8.0)
    canvas.setFillColor(gray)
    canvas.drawString(edge, line_y - 17, label)
    canvas.linkURL(
        url, (edge, line_y - 21, W - 98, line_y - 5), relative=0, thickness=0
    )
    canvas.drawRightString(W - edge, line_y - 17, f"{canvas.getPageNumber()} / 6")
    canvas.showPage()


def en(lang):
    return lang == "en"


def tx(lang, e, f):
    return e if en(lang) else f


contents = [
    (
        "Verify the software and the site",
        "Vérifier la distribution et le site",
        "Use this sheet on the authorized CPU-only testnet host. Record the release, the enrolled role and the independently held checkpoint before starting a service.",
        "Utiliser cette fiche sur l’hôte autorisé du réseau d’essai, en mode processeur. Consigner la version, le rôle inscrit et le point de contrôle conservé indépendamment avant de démarrer le service.",
    ),
    (
        "Recover an observer after an interruption",
        "Reprendre un observateur après une interruption",
        "A keyless observer reconstructs the public history. Its output gives witnesses and operators a common point for comparing what was finalized.",
        "Un observateur dépourvu de clé de signature reconstruit l’historique public. Le résultat permet aux témoins et aux exploitants de comparer ce qui a été finalisé.",
    ),
    (
        "Reconcile an institutional recovery",
        "Rapprocher les données après une reprise",
        "Run the portable assessment on two frozen exports from the same scope. The public exercise can be reproduced offline with Python 3.10 or later.",
        "Exécuter l’évaluation portable sur deux exports figés de même périmètre. L’exercice public est reproductible hors ligne avec Python 3.10 ou une version ultérieure.",
    ),
]
for lang in ("en", "fr"):
    t = lambda e, f: tx(lang, e, f)

    def start(i):
        a, b, c, d = contents[i]
        return heading(i, lang, t(a, b), t(c, d))

    y = start(0)
    y = group(
        y,
        t(
            "Release used for the installation reference",
            "Version de référence pour l’installation",
        ),
        release["tag"] + "  ·  " + release["source"],
    )
    y = paragraph(
        y,
        t(
            "Obtain the manifest, Sigstore bundle, wheel and operator kit from the immutable release. Use the complete operator guide to verify the signer workflow, release branch, full source commit and SHA-256 of each installed file.",
            "Obtenir le manifeste, le dossier Sigstore, le paquet wheel et la trousse d’exploitation de la version immuable. Suivre le guide complet pour vérifier le processus signataire, la branche, le commit complet et le SHA-256 de chaque fichier installé.",
        ),
    )
    y = group(
        y,
        t(
            "Check the site and the approved runtime",
            "Contrôler l’hôte et l’environnement approuvé",
        ),
        t(
            "Run the read-only site checks in the authorized systemd session. PYTHON is the absolute path to the reviewed service interpreter. Run doctor with the same approved provider configuration and account the service will use.",
            "Lancer les contrôles en lecture seule dans la session systemd autorisée. PYTHON désigne le chemin absolu de l’interpréteur approuvé. Exécuter doctor avec le même fournisseur et le même compte que le service.",
        ),
    )
    y = codeblock(
        y,
        [
            "hostnamectl --static",
            "systemctl is-system-running",
            "timedatectl status",
            "df -h /var/lib /var/log /var/backups",
            "df -i /var/lib /var/log /var/backups",
            '"${PYTHON:?}" -I -m cryptogenesis doctor',
        ],
    )
    y = group(
        y,
        t(
            "Accept enrollment before starting a role",
            "Valider l’inscription avant le démarrage",
        ),
        t(
            "Match the chain ID, topology digest, CA digest, role certificate and recent independently held checkpoint. Stage the public configuration twice. Require an identical second result. Resolve a conflicting file, unavailable provider, stale head or missing custody material with its owner.",
            "Comparer l’identité de chaîne, les empreintes de la topologie et de l’AC, le certificat du rôle et un point de contrôle indépendant récent. Préparer deux fois la configuration publique. Exiger le même résultat. Traiter tout conflit, fournisseur absent, point périmé ou matériel de garde manquant avec son responsable.",
        ),
    )
    y = group(
        y,
        t("Evidence to retain", "Preuves à conserver"),
        t(
            "Record host and service versions, path and provider hashes, public enrollment digest, healthy units, actual peer and observer progress, alarm delivery and the off-site restore receipt. A separate custodian confirms the terminal checkpoint.",
            "Consigner les versions, les chemins et empreintes des fournisseurs, l’inscription publique, la santé des unités, la progression des pairs et de l’observateur, la réception de l’alerte et la reprise hors site. Un dépositaire distinct confirme le point final.",
        ),
    )
    end(
        y,
        t(
            "Open the immutable release and signed downloads",
            "Ouvrir la version immuable et ses téléchargements signés",
        ),
        repo + "/releases/tag/" + release["tag"],
    )

    y = start(1)
    y = group(
        y,
        t("Preserve the last accepted state", "Conserver le dernier état accepté"),
        t(
            "Record the last separately witnessed chain, height, tip and state root. Preserve the original evidence and pending obligations. Fence any signer whose durable voting state is uncertain. Compare independent sources before resuming admission.",
            "Consigner la chaîne, la hauteur, la tête et la racine d’état du dernier point attesté séparément. Conserver les preuves d’origine et les obligations ouvertes. Isoler tout signataire dont l’état de vote durable est incertain. Comparer les sources indépendantes avant de reprendre l’admission.",
        ),
    )
    y = group(
        y,
        t("Replay into a fresh directory", "Rejouer dans un répertoire neuf"),
        t(
            "Use the authenticated native-seal operator kit. KIT and PYTHON select its verified tools. ARCHIVE_ROOT is the retained public backup. PIN_FILE comes from the checkpoint custodian. RESTORE_PARENT is a new writable directory. The commands refuse an existing destination.",
            "Utiliser la trousse authentifiée pour les sceaux natifs. KIT et PYTHON sélectionnent les outils vérifiés. ARCHIVE_ROOT contient la sauvegarde publique. PIN_FILE provient du dépositaire du point de contrôle. RESTORE_PARENT est un répertoire accessible en écriture. Les commandes refusent une destination existante.",
        ),
    )
    y = codeblock(
        y,
        [
            "set -eu",
            ': "${KIT:?}" "${PYTHON:?}" "${ARCHIVE_ROOT:?}"',
            ': "${PIN_FILE:?}" "${RESTORE_PARENT:?}"',
            'test -d "$RESTORE_PARENT"',
            'test ! -e "$RESTORE_PARENT/observer"',
            '"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" recover '
            + chr(92),
            '  --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" ' + chr(92),
            '  --observer "$RESTORE_PARENT/observer"',
        ],
    )
    y = group(
        y,
        t(
            "Confirm continuity and record elapsed time",
            "Confirmer la continuité et chronométrer la reprise",
        ),
        t(
            "Compare the recovered chain, height, tip, state root, rights and outstanding settlement or refund identifiers with separately retained evidence. Record interruption time, verified durable restart, catch-up and any lost interval. Follow the certified successor rules once a governed transition has finalized.",
            "Comparer la chaîne, la hauteur, la tête, la racine d’état, les droits et les règlements ou remboursements ouverts avec les preuves conservées séparément. Mesurer l’interruption, la reprise durable, le rattrapage et l’intervalle perdu. Appliquer les règles du successeur dès qu’une transition gouvernée est finalisée.",
        ),
    )
    y = paragraph(
        y,
        t(
            "Measured example. A 4,710-block rehearsal on one consumer host took 16.791 seconds from a forced stop to an authenticated durable head and 20.213 seconds to reach its terminal checkpoint. Sites need their own timing and recovery objectives.",
            "Exemple mesuré. Sur un hôte de vérification, l’essai de 4 710 blocs a pris 16,791 secondes de l’arrêt forcé à la tête durable authentifiée et 20,213 secondes jusqu’au point terminal. Chaque site mesure ses propres délais et objectifs.",
        ),
        "small",
    )
    end(
        y,
        t(
            "Source and measured populated-history campaign",
            "Source et essai mesuré de l’historique peuplé",
        ),
        "https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140874102",
    )

    y = start(2)
    y = group(
        y,
        t("Start with the public sample", "Commencer par l’exemple public"),
        t(
            "In the worldwide kit, use the directory containing cryptogenesis_assess.py and its examples. The matching pair has the same records in a different order. The altered pair preserves currency totals but changes individual records.",
            "Dans la trousse mondiale, ouvrir le dossier contenant cryptogenesis_assess.py et ses exemples. La paire conforme conserve les mêmes enregistrements dans un ordre différent. La paire modifiée conserve les totaux par devise mais altère des enregistrements.",
        ),
    )
    y = codeblock(
        y,
        [
            "python3 cryptogenesis_assess.py --version",
            "python3 cryptogenesis_assess.py continuity " + chr(92),
            "  examples/records-before.json examples/records-recovered.json",
            "python3 cryptogenesis_assess.py continuity " + chr(92),
            "  examples/records-before.json examples/records-altered.json",
        ],
    )
    y = group(
        y,
        t("Interpret the exit status", "Interpréter le code de sortie"),
        t(
            "Matching records return 0. A completed comparison with differences returns 2. Invalid input or a wrong baseline digest returns 1. The public altered example identifies three changed records. A comparison over 10,000 synthetic records matched a separate SQLite reference on all 102 changes.",
            "Des enregistrements identiques donnent le code 0. Une comparaison terminée avec des écarts donne le code 2. Une entrée invalide ou une mauvaise empreinte de référence donne le code 1. L’exemple public signale trois enregistrements modifiés. Sur 10 000 enregistrements synthétiques, SQLite a confirmé les mêmes 102 écarts.",
        ),
    )
    y = group(
        y,
        t(
            "Run an authorized institutional trial",
            "Mener un essai institutionnel autorisé",
        ),
        t(
            "The institution chooses a single service, a quiescent interval and pseudonymous export identifiers. Retain the before_sha256 with an independent custodian. Supply it using --expected-before-sha256. Compare ownership, rights, amount, currency and obligation state. Review every variance with an authorized records owner.",
            "L’établissement choisit un service, une période sans écritures et des identifiants pseudonymisés. Confier before_sha256 à un dépositaire indépendant, puis le transmettre avec --expected-before-sha256. Comparer titulaire, droits, montant, devise et état des obligations. Faire examiner chaque écart par le responsable autorisé.",
        ),
    )
    y = paragraph(
        y,
        t(
            "Keep data, keys, decisions and authorization on the institution’s premises or its approved infrastructure. Any production decision belongs to its risk, custody, operations and records authorities.",
            "Conserver données, clés, décisions et autorisations sur l’infrastructure approuvée de l’établissement. La décision de production appartient à ses responsables des risques, de la garde, des opérations et des registres.",
        ),
        "small",
    )
    end(
        y,
        t(
            "Open the deployment documentation center",
            "Ouvrir le centre de documentation",
        ),
        "https://montrealai.github.io/CRYPTOGENESIS/"
        + ("docs.html" if en(lang) else "docs-fr.html"),
    )
canvas.save()
print(OUT, OUT.stat().st_size)
