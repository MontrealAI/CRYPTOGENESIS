"""Bilingual, offline entry point for TOKENOGENESIS availability evidence."""

from argparse import ArgumentParser
import json
from pathlib import Path

from cryptogenesis.codec import loads
from cryptogenesis.research_storage import read_bounded

from .study import freeze, qualification, reference, settlement_fixture
from .proposal import proposal
from .studio import render


WORDS = {
    "en": {"description": "Compare funded validator availability contracts in a valueless simulation.",
           "scope": "Offline research only. No live accounts or financial authority.",
           "reference": "Reference", "feasible": "feasible", "screened": "Confirmation cases",
           "defer": "Cases with no viable offer", "passes": "Cases passing per mechanism",
           "error": "Could not verify the research evidence", "freeze": "calibration freeze file",
           "operations": "Operation", "output": "Output format", "settled": "Replay of funded simulated service",
           "reserved": "Maximum reservation", "closing": "Closing payer credits"},
    "fr": {"description": "Comparer des contrats financés de disponibilité dans une simulation sans valeur.",
           "scope": "Recherche hors ligne. Aucun compte actif ni pouvoir financier.",
           "reference": "Référence", "feasible": "réalisables", "screened": "Cas de confirmation",
           "defer": "Cas sans offre viable", "passes": "Cas réussis par mécanisme",
           "error": "Impossible de vérifier les preuves de recherche", "freeze": "fichier de calibration figée",
           "operations": "Opération", "output": "Format de sortie", "settled": "Relecture du service financé simulé",
           "reserved": "Réservation maximale", "closing": "Crédits restants du payeur"},
}
FAMILY_LABELS = {
    "rc12_fee_share": ("RC.12 fee share", "Partage des frais RC.12"),
    "uniform_proof": ("Uniform proof bonus", "Prime uniforme sur preuve"),
    "indexed_proof": ("Role-specific proof bonus", "Prime par rôle sur preuve"),
    "retainer_and_proof": ("Retainer plus proof bonus", "Forfait et prime sur preuve"),
    "conventional_service": ("Conventional verified service", "Service vérifié conventionnel"),
}


def display(result, operation, language):
    words = WORDS[language]
    rows = [words["scope"]]
    if operation == "reference":
        rows.append(f'{words["reference"]} — {result["feasible"]}/{result["scenarios"]} {words["feasible"]}')
    elif operation == "qualify":
        rows.extend((f'{words["screened"]} — {result["case_count"]}', f'{words["defer"]} — {result["decline_count"]}',
                     words["passes"]))
        for key, count in result["family_pass_counts"].items():
            rows.append(f'  {FAMILY_LABELS[key][int(language == "fr")]} — {count}')
    else:
        dispatch = result["receipt"]["disposition"]
        rows.extend((words["settled"], f'{words["reserved"]} — {dispatch["committed_credits"]}',
                     f'{words["closing"]} — {dispatch["closing_payer_credits"]}'))
    return "\n".join(rows)


def read_freeze(path):
    return loads(read_bounded(path, 128 * 1024)) if path is not None else freeze()


def main(argv=None):
    language_parser = ArgumentParser(add_help=False)
    language_parser.add_argument("--lang", choices=tuple(WORDS), default="en")
    language = language_parser.parse_known_args(argv)[0].lang
    words = WORDS[language]
    parser = ArgumentParser(description=words["description"], parents=[language_parser])
    parser.add_argument("operation", choices=("reference", "freeze", "qualify", "replay", "studio", "proposal"),
                        help=words["operations"])
    parser.add_argument("--freeze", type=Path, help=words["freeze"])
    parser.add_argument("--format", choices=("json", "text"), default="json", help=words["output"])
    args = parser.parse_args(argv)
    try:
        if args.operation == "reference":
            result = reference()
        elif args.operation == "freeze":
            result = freeze()
        elif args.operation in ("qualify", "studio"):
            result = qualification(read_freeze(args.freeze))
        elif args.operation == "proposal":
            result = proposal(read_freeze(args.freeze))
        else:
            _, _, events, result = settlement_fixture(read_freeze(args.freeze))
            result = {"submitted_events": events, "receipt": result}
    except (OSError, ValueError) as exc:
        parser.exit(1, f'{words["error"]}\n{exc}\n')
    if args.operation == "studio":
        print(render(result, args.lang))
    elif args.format == "text" and args.operation not in ("freeze", "proposal"):
        print(display(result, args.operation, args.lang))
    else:
        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()
