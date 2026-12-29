"""Private R3.11 scheduling supplement. No live endpoint. All keys are disposable."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from cryptogenesis import codec, evolution38 as E, ledger as L, wallet
import q17
from q17 import check, F, read
from cryptogenesis.founding37 import require
import rise_series as series

REVIEW = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"
WHEEL = "10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4"
PARTIES = {"agent", "human", "provider"}
BUYERS = PARTIES | {"admitter", "founder"}
REVIEWERS = ["review1", "review2", "review3"]


def binding():
    paths = [Path(module.__file__) for module in (q17, series, series.work)] + [Path(__file__)]
    return codec.digest("q20-series-build", dict(wheel=WHEEL, review=REVIEW,
        modules={p.name: sha256(p.read_bytes()).hexdigest() for p in paths}))


def terms(book, parent, height):
    prior = book["paid"]
    setup = int(not prior)
    return dict(parent=parent, number=len(prior) + 1, expires=height + 2, route="C",
                owner="human", provider="provider", worker="agent", gross=10,
                costs=dict(setup=setup, execution=3-setup, review=0, recovery=1, exit=1, fees=0),
                funding="settled net" if prior else "provider balance",
                source=codec.digest("q20-previous", prior[-1]) if prior else "",
                scope="one local scheduling result, no delegation, no further obligation",
                rights="customer receives result, provider retains table, cancel before acceptance",
                settlement="one verified delivery, gross to provider, fixed package to agent",
                inventor="gov-1 recused", consideration="valueless TEST only")


def delivery(book):
    parents = [entry["terms"]["parent"] for entry in book["paid"]] + [book["order"]["parent"]]
    return dict(order=codec.digest("q20-purchase", book["order"]),
                result=series.study(parents)["orders"][-1])


def release(book):
    book.update(available=book["available"] + book["invested"], invested=0, order={})


class SeriesLedger(E.Evolution):
    def __init__(self, origin, trust, crypto=None):
        super().__init__(origin, trust, crypto)
        require(trust["build"] == binding() and F.opening.PINS["package"] == REVIEW,
                "different TEST experiment")
        self._state["series"] = dict(available=0, invested=0, paid=[], order={})

    def _apply(self, state, item, height):
        book, accounts, b = state["series"], state["accounts"], state["a27"]
        body = L._object(L._object(item, label="item").get("body"), label="body")
        action = body.get("action")
        if book["order"] and height > book["order"]["expires"]:
            release(book)
        if action not in ("series-buy", "series-pay", "series-cancel"):
            super()._apply(state, item, height)
            if book["order"] and (body["kind"] != "transfer" or state["a28"]["dispute"]):
                # Any authority or recovery event releases unearned work.
                release(book)
            if body["kind"] == "transfer" and body["actor"] == "provider":
                book["available"] = max(0, book["available"] - body["payload"]["amount"])
        else:
            L._object(item, {"body", "signatures"}, "series")
            sigs = L._object(item["signatures"], label="signatures")
            data = L._object(body.get("data"), label="series data")
            require(b["mode"] == "G" and not state["a28"]["dispute"] and
                    codec.canonical(body) == codec.canonical(self.proposal(action, data)), "stale order")
            require("gov-1" not in sigs, "inventor recused")
            if action == "series-buy":
                require(not book["order"] and len(book["paid"]) < 4, "no further purchase")
                require(codec.canonical(data) == codec.canonical(terms(book, self.tip, height)),
                        "wrong purchase terms")
                self.check(sigs, body, BUYERS, b["roles"], accounts, b["seats"])
                if book["paid"]:
                    require(book["available"] >= 5, "insufficient net")
                    book["available"] -= 5
                    book["invested"] = 5
                book["order"] = deepcopy(data)
            elif action == "series-cancel":
                who = next(iter(sigs), "")
                require(book["order"] and data == {} and who in PARTIES and len(sigs) == 1,
                        "no cancellation right")
                self._authorize(accounts[who]["policy"], sigs[who], F.message(who, body), [], all_keys=True)
                release(book)
            else:
                require(book["order"], "no funded order")
                self.check(sigs, body, {"agent"}, b["roles"], accounts)
                require(codec.canonical(data) == codec.canonical(delivery(book)), "delivery mismatch")
                # All parties already authorized these exact atomic conditional debits.
                order = book["order"]
                gross, cost = order["gross"], sum(order["costs"].values())
                accounts["human"]["balance"] -= gross
                accounts["provider"]["balance"] += gross - cost
                accounts["agent"]["balance"] += cost
                book["paid"].append(dict(terms=order, delivery=deepcopy(data), receipt=height,
                                         funded_from_net=book["invested"], net=gross-cost))
                book["available"] += gross - cost
                release(book)
            b["sequence"] += 1
            b["anchor"] = codec.digest("q20-series", [height, self.tip, body])
        if book["order"]:
            require(accounts["human"]["balance"] >= book["order"]["gross"] and
                    accounts["provider"]["balance"] >= sum(book["order"]["costs"].values()), "held funds")


def extend(chain, root, trust, keys, failures, founder):
    check(chain.height == 15, "setup")
    voters = ["gov-2", "gov-3", "gov-4", "gov-5"]
    panel = ["agent"] + REVIEWERS
    approvals = sorted(BUYERS) + voters + REVIEWERS

    def sign(name, message):
        return wallet.sign_message(chain.crypto, keys[name], message)

    def decision(action, data, roles):
        body = chain.proposal("series-" + action, data)
        return dict(body=body, signatures={r: sign(r, F.message(r, body)) for r in roles})

    def book():
        return chain.state["series"]

    def buy():
        return decision("buy", terms(book(), chain.tip, chain.height + 1), approvals)

    def seal(item):
        draft = deepcopy(item)
        body = chain.prepare_block([draft])
        draft["body"]["data"].clear()
        block = dict(body=body, certificate={v: sign(v, chain.finality_message(body))
                                             for v in ("v1", "v2", "v3")})
        receipt = chain.commit(block)
        if item["body"]["action"] == "series-buy":
            check(book()["order"] == item["body"]["data"], "mutable purchase")
        if item["body"]["action"] == "series-pay":
            check(book()["paid"][-1]["delivery"] == item["body"]["data"], "mutable delivery")
        (root / str(chain.height)).write_bytes(codec.canonical(
            dict(block=block, receipt=receipt, status=F.status(chain.state["a27"]))))

    def probe(item, reason):
        refuse(chain, item, reason)
        (root / ("probe-" + str(chain.height))).write_bytes(codec.canonical(item))

    first = buy()
    probe(dict(first, signatures={k: v for k, v in first["signatures"].items() if k != "provider"}),
          "unrecognized capacity")
    for i in range(4):
        seal(first if i == 0 else buy())
        if i == 1:
            # Customer cancels before any delivery, restoring all committed net.
            check(book()["invested"] == 5 and not book()["available"], "reservation")
            seal(decision("cancel", {}, ["human"]))
            check(not book()["invested"] and book()["available"] == 5, "unused reservation")
            probe(decision("pay", {}, panel), "no funded order")
            seal(buy())  # Separate fresh opt-in from every party.
        data = delivery(book())
        if i == 0:
            bad = dict(data, result=dict(data["result"], optimum=data["result"]["optimum"] + 1))
            probe(decision("pay", bad, panel), "delivery mismatch")
        if i == 2:
            body = chain.transaction("transfer", "provider", dict(to="agent", amount=20))
            probe(L.envelope(body, sign("provider", L.tx_message(body))), "held funds")
            chain = q17.replay(root, trust, chain.height, SeriesLedger)
        if i == 3:
            probe(decision("pay", data, ["agent"]), "review quorum")
        pay = decision("pay", data, panel)
        seal(pay)
        refuse(chain, pay, "stale order")
    probe(buy(), "no further purchase")
    return chain.tip


def refuse(chain, item, reason):
    before = chain.tip, chain.state
    try:
        chain.prepare_block([item])
    except L.LedgerError as err:
        check(reason in str(err), str(err))
    else:
        raise ValueError("unexpected acceptance")
    check(before == (chain.tip, chain.state), "partial effect")


def replay(root, origin, tip, timing=None):
    trust = read(root / "trust")
    check(trust["origin"] == origin, "different trusted origin")
    chain = q17.replay(root, trust, 15, SeriesLedger)
    q17.report(chain)
    probes = {15: "unrecognized capacity", 16: "delivery mismatch", 19: "no funded order",
              22: "held funds", 24: "review quorum", 25: "no further purchase"}
    parents = []
    for height in range(15, 26):
        if height in probes:
            refuse(chain, read(root / ("probe-" + str(height))), probes[height])
        if height == 25:
            break
        saved = read(root / str(height + 1))
        item, = saved["block"]["body"]["transactions"]
        if height in (15, 19, 21, 23):
            parents.append(chain.tip)
        check(chain.commit(saved["block"]) == saved["receipt"] and
              F.status(chain.state["a27"]) == saved["status"], "certified history")
        book = chain.state["series"]
        if height == 18:
            check(item["body"]["action"] == "series-cancel" and not book["order"] and
                  book["available"] == 5 and not book["invested"], "release")
        if item["body"]["action"] == "series-pay":
            refuse(chain, item, "stale order")
    check(chain.tip == tip, "different trusted tip")
    state = chain.state
    balances = {k: a["balance"] for k, a in state["accounts"].items()}
    check(balances == dict(human=57, provider=32, reserve=88, agent=123)
          and sum(balances.values()) == 300, "conservation")
    trial = series.study(parents, timing)
    paid = state["series"]["paid"]
    check([r["delivery"]["result"] for r in paid] == trial["orders"] and
          [r["receipt"] for r in paid] == [17, 21, 23, 25], "work and receipts")
    check(not book["invested"] and not book["order"] and book["available"] == 20 and
          [r["funded_from_net"] for r in paid] == [0, 5, 5, 5], "unencumbered proceeds")
    return dict(origin=origin, tip=tip, build=binding(), setup=15, height=25, parents=parents,
                balances=balances, receipts=[dict(r, delivery=r["delivery"]["order"]) for r in paid],
                probes={str(h): why for h, why in probes.items()}, replays_declined=4,
                available=book["available"], comparison=trial)


def main(mode, wheel, dest, *pins):
    check(sha256(wheel.read_bytes()).hexdigest() == WHEEL, "expected R3.11 TEST build")
    site = Path(E.__file__).resolve().parents[1]
    with ZipFile(wheel) as z:
        for name in z.namelist():
            check((site / name).read_bytes() == z.read(name), "installed " + name)
    root = dest / "history"
    if mode == "run" and not pins:
        dest.mkdir(mode=0o700)
        tip = q17.run(root, binding(), SeriesLedger, extend)
        origin = read(root / "trust")["origin"]
        timing = []
        report = replay(root, origin, tip, timing)
        (dest / "evidence.json").write_bytes(codec.canonical(report))
        (dest / "solver-ns.json").write_text(json.dumps(timing, indent=2))
    else:
        check(mode == "replay" and len(pins) == 2, "provide independent origin and terminal tip")
        report = replay(root, *pins)
        check(codec.canonical(report) == (dest / "evidence.json").read_bytes(), "summary mismatch")
    print(json.dumps(dict(origin=report["origin"], tip=report["tip"], balances=report["balances"],
                          available=report["available"], transitions=report["comparison"]["transitions"],
                          strictly_lower=report["comparison"]["strictly_lower"]), indent=2))


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), *sys.argv[4:])
