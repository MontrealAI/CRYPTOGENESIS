"""Exercise both actual offline scenario portals against the independently checked exact output."""

import argparse
import json
import math
import re
from fractions import Fraction
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--chromium", type=Path, help="Use an existing Chromium or Chrome headless binary."
)
parser.add_argument("--assets", type=Path, default=Path(__file__).resolve().parents[2] / "docs/stellar-genesis")
parser.add_argument("--base-url", help="Optional HTTP root serving these same static assets")
args = parser.parse_args()
assets = args.assets.resolve()
results = json.loads((assets / "scenario-results.json").read_bytes())
units = {
    "s": 1,
    "min": 60,
    "h": 3600,
    "days": 86400,
    "j": 86400,
    "years": 31557600,
    "ans": 31557600,
}


def check(display, expected, scale=1):
    canonical = display.replace("\u202f", "").replace("\xa0", "")
    if lang == "fr":
        canonical = canonical.replace(",", ".")
    else:
        canonical = canonical.replace(",", "")
    match = re.match(r"[0-9]+(?:[.][0-9]+)?(?:E[-+]?\d+)?", canonical)
    assert match, (lang, display)
    n = float(match[0]) * scale
    exact = float(Fraction(str(expected)))
    assert abs(exact - n) <= max(1e-110, abs(exact) * 0.00051), (
        display,
        expected,
        scale,
    )


def seconds(display, expected):
    check(display, expected, units[display.rsplit(" ", 1)[1]])


receipts = []
with sync_playwright() as p:
    b = p.chromium.launch(
        executable_path=str(args.chromium) if args.chromium else None,
        args=["--no-sandbox"],
    )
    for lang in ["en", "fr"]:
        page = b.new_page(viewport={"width": 1280, "height": 720})
        errors = []
        http = []
        page.on("pageerror", lambda e, captured=errors: captured.append(str(e)))
        page.on(
            "request",
            lambda r, captured=http: (
                captured.append(r.url)
                if r.url.startswith(("https:", "http:"))
                else None
            ),
        )
        source = assets / f"model-{lang}.html"
        page.goto(args.base_url.rstrip("/") + "/" + source.name if args.base_url else source.as_uri())
        for link in page.locator("a[href]").evaluate_all(
            "nodes=>nodes.map(a=>a.getAttribute('href'))"
        ):
            path = urlsplit(link)
            if not path.scheme:
                if path.path:
                    assert (assets / path.path).is_file(), link
                elif path.fragment:
                    assert page.locator("#" + path.fragment).count() == 1, link
        for case in results["workloads"]:
            page.locator("[name=horizon]").select_option(case["horizon"])
            page.locator("[name=preset]").select_option(case["case"])
            o = case["outputs"]
            assert page.locator("#message").inner_text() == ""
            check(page.locator("#demand").inner_text(), o["economic_events_s"])
            seconds(page.locator("#flight").inner_text(), o["round_trip_floor_s"])
            check(
                page.locator("#queue").inner_text(),
                o["steady_ingress_whole_round_buffer_bytes"],
            )
            incoming, service = page.locator("#load").inner_text().split(" / ")
            check(incoming, o["wire_arrival_Bps"])
            check(service, o["duty_adjusted_service_Bps"])
            if o["catchup_s"] is not None:
                seconds(page.locator("#drain").inner_text(), o["catchup_s"])
            else:
                assert page.locator("#drain").inner_text() in [
                    "No finite drain time",
                    "Aucun rattrapage fini",
                ]
        snapshot = page.locator("#demand").inner_text()
        for record in results["energy"]:
            exp = round(math.log10(float(record["captured_fraction"])))
            page.locator("#fraction").fill(str(exp))
            page.locator("#temperature").select_option(record["temperature_K"])
            check(page.locator("#watts").inner_text(), record["delivered_W"])
            check(page.locator("#area").inner_text(), record["one_sided_radiator_m2"])
            assert page.locator("#demand").inner_text() == snapshot
        for name, val in [
            ("contact_percent", "101"),
            ("participant_count", "0.5"),
            ("participant_count", "9007199254740992.1"),
            ("path_distance", "0x10"),
            ("path_distance", "1e-999"),
            ("wire_bytes_per_cross_round", "0"),
            ("link_megabit_per_second", ""),
        ]:
            page.locator(f"[name={name}]").fill(val)
            assert (
                page.locator("#message").inner_text()
                and page.locator("#flight").inner_text() == "—"
            ), (name, val)
            page.locator("#restore").click()
        page.locator("[name=cross_domain_percent]").fill("0")
        assert page.locator("#drain").inner_text() == "0 s"
        for name, value in [
            ("participant_count", "86400"),
            ("active_percent", "100"),
            ("events_per_active_participant_day", "1"),
            ("cross_domain_percent", "100"),
            ("wire_bytes_per_cross_round", "100"),
            ("link_megabit_per_second", "0.0008"),
            ("contact_percent", "100"),
            ("outage_hours", "1"),
        ]:
            page.locator(f"[name={name}]").fill(value)
        assert page.locator("#drain").inner_text() in [
            "No finite drain time",
            "Aucun rattrapage fini",
        ]
        check(page.locator("#queue").inner_text(), 360000)
        page.locator("[name=link_megabit_per_second]").fill("0.0016")
        seconds(page.locator("#drain").inner_text(), 3600)
        for w in [320, 1280]:
            page.set_viewport_size({"width": w, "height": 720})
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            ), (lang, w)
        page.goto(args.base_url.rstrip("/") + "/" + source.name if args.base_url else source.as_uri())
        page.keyboard.press("Tab")
        assert page.locator("a.skip").evaluate("e=>e===document.activeElement")
        if args.base_url:
            assert all(urlsplit(url).netloc == urlsplit(args.base_url).netloc for url in http), http
        else:
            assert not http, http
        assert not errors, errors
        receipts.append(
            {
                "language": lang,
                "workloads": 14,
                "thermal_cases": 8,
                "editable_adverse_inputs": 7,
                "keyboard_skip": True,
                "tested_widths": [320, 1280],
                "offline": args.base_url is None,
            }
        )
        page.close()
    version = b.version
    b.close()
print(json.dumps({"browser": version, "cases": receipts}, indent=2))
