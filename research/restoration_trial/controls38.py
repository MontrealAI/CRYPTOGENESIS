"""Bilingual offline status, proposal drafting and native signature review."""
import argparse
from pathlib import Path
from controls37 import panel
from q17 import read, replay, codec, check
from q18 import E


def main():
    parser = argparse.ArgumentParser(description="Governance TEST / Gouvernance TEST")
    parser.add_argument("language", choices=["en", "fr"])
    parser.add_argument("history", type=Path)
    parser.add_argument("height", type=int)
    parser.add_argument("origin")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--inspect", type=Path, help="Review envelope / Vérifier les signatures")
    group.add_argument("--draft", nargs=4, metavar=("ACTION", "INPUT", "UNTIL", "OUTPUT"),
                       help="Draft only / Brouillon uniquement")
    args = parser.parse_args()
    trust = read(args.history/"trust")
    check(trust["origin"] == args.origin and args.height >= 0, "origin or height")
    chain = replay(args.history, trust, args.height, E.Evolution)
    fr = args.language == "fr"
    state = chain.state["a28"]
    print("Bureau actif · prochain · litige" if fr else "Active office · pending · dispute")
    print(" · ".join(state[k] or "—" for k in ("active","pending","dispute")))
    print("Création → nomination → activation → exercice" if fr else
          "Establish → enroll → activate → exercise")
    for name, office in state["offices"].items():
        words = dict(established="créé", enrolled="titulaire inscrit", active="actif", retired="retiré")
        print(name, words[office["stage"]] if fr else office["stage"])
    item = None
    if args.inspect:
        item = read(args.inspect)
    elif args.draft:
        action, source, until, dest = args.draft
        check(action in E.GOV | {"appoint"}, "action")
        if action == "establish":
            data = E.plan(state["generation"]+1, source, state["active"])
        elif action == "activate":
            data = dict(office=source)
        else:
            data = read(Path(source))
        create = chain.proposal if action == "appoint" else chain.office
        item = dict(body=create(action, data, int(until)), signatures={})
        with Path(dest).open("xb") as f:
            f.write(codec.canonical(item))
    if item and item["body"].get("kind") == "a28":
        print("Un brouillon ne confère aucun pouvoir." if fr else "A draft grants no authority.")
    valid = panel(chain, fr, item)
    if args.inspect and not valid:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
