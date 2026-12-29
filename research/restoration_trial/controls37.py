"""Offline bilingual A27 controls for disposable certificates. No private keys."""
import argparse
from pathlib import Path
from q17 import read, replay, F, codec, check


def panel(chain, fr, item=None):
    def say(en, french):
        print(french if fr else en)
    b = chain.state["a27"]
    n = len(b["seats"])
    k = F.threshold(n)
    mode = "hold" if b["mode"] == "B" and chain.height+1 > b["expiry"] else b["mode"]
    say("Disposable TEST only · no adoption", "TEST temporaire uniquement · aucune adoption")
    say(f"Block {chain.height} · roster epoch {b['epoch']}", f"Bloc {chain.height} · époque {b['epoch']}")
    if mode == "G":
        say(f"Ordinary governance · {k} of {n}", f"Gouvernance ordinaire · {k} sur {n}")
    elif mode == "B":
        say(f"Founding mandate through block {b['expiry']} · no Governor votes",
            f"Mandat fondateur jusqu’au bloc {b['expiry']} · aucun vote de gouverneur")
    else:
        say("Founding authority unavailable", "Autorisation fondatrice indisponible")
    say(f"Seats {n} · opening target {b['opening']} · due {b['due']} TEST",
        f"Sièges {n} · cible initiale {b['opening']} · à payer {b['due']} TEST")
    for name, seat in sorted(b["seats"].items()):
        print(name, "·", seat["control"], "·", seat["effective"])
    say("To add a seat, supply its public policy, control group and review evidence. No incumbent vote.",
        "Pour ajouter un siège, fournir la politique publique, le groupe de contrôle et la preuve d’examen. Aucun vote des titulaires.")
    if item is None:
        return
    body = item["body"]
    print(codec.canonical(body).decode())
    signed = set(item["signatures"])
    say("Submitted signatures", "Signatures présentées")
    print(", ".join(sorted(signed)) or "—")
    if body.get("action") == "appoint":
        missing = {"founder", "accept"} - signed
        r = max(0, 3-len(signed & F.REVIEW))
        say(f"Still needed · {sorted(missing)} · reviewers {r}",
            f"À obtenir · {sorted(missing)} · évaluateurs {r}")
    try:
        chain.prepare_block([item])
    except ValueError as e:
        say("On hold. Correct the evidence or seek review under Article 10.",
            "En attente. Corriger les preuves ou demander un réexamen selon l’article 10.")
        print(str(e))
        return False
    say("Signatures verified. Native certification pending.",
        "Signatures vérifiées. Certification native en attente.")
    return True


def main():
    p = argparse.ArgumentParser(description="Offline TEST / TEST hors ligne")
    p.add_argument("lang", choices=["en", "fr"])
    p.add_argument("history", type=Path)
    p.add_argument("height", type=int)
    p.add_argument("origin_pin")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--inspect", type=Path)
    group.add_argument("--nominate", nargs=3, metavar=("DATA", "UNTIL", "OUTPUT"))
    args = p.parse_args()
    trust = read(args.history/"trust")
    check(trust["origin"] == args.origin_pin and args.height >= 0, "origin or height")
    chain = replay(args.history, trust, args.height)
    item = None
    if args.inspect:
        item = read(args.inspect)
    if args.nominate:
        data, until, output = args.nominate
        item = dict(body=chain.proposal("appoint", read(Path(data)), int(until)), signatures={})
        with Path(output).open("xb") as f:
            f.write(codec.canonical(item))
    valid = panel(chain, args.lang == "fr", item)
    if args.inspect and not valid:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
