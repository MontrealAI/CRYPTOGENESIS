"""Qualify the browser wallet and public relay on a disposable native TEST network."""

from argparse import ArgumentParser
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
from time import time
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import json

from cryptogenesis import archive, history, history_renewal, ledger, submission, wallet, wallet_sdk, wallet_update
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_network import profile_pin
from qualification.wallet_journey import JourneyNetwork
from qualification.sovereign_key_recovery.reference import candidate_account_id, recover_keys


def _input(page, selector, value):
    page.locator(selector).set_input_files({"name": "public.json", "mimeType": "application/json",
                                             "buffer": canonical(value)})


def _download(page, selector):
    with page.expect_download() as event:
        page.locator(selector).click()
    return loads(Path(event.value.path()).read_bytes())


def _profile(page, profile, selector):
    _input(page, "#profile", profile)
    page.locator(selector).fill(profile_pin(profile))
    page.locator("#network button").click()


def _release_approval(fixture, packaged, source):
    signers = {f"release-{i}": wallet.new_keys(fixture.crypto, ledger.PQ_ONLY_ALGORITHMS) for i in range(3)}
    policy = {"schema": wallet_update.POLICY, "minimum_sequence": 1, "threshold": 3,
              "signers": {name: {suite: key.public_key for suite, key in keys.items()}
                          for name, keys in signers.items()}}
    stamp = int(time())
    manifest = {"schema": wallet_update.RELEASE, "sequence": 1, "commit": source,
                "filename": packaged.name, "issued_at": stamp - 1, "expires_at": stamp + 3600,
                "size": packaged.stat().st_size, "sha256": sha256(packaged.read_bytes()).hexdigest()}
    signatures = {name: wallet.sign_message(fixture.crypto, keys, wallet_update.message(manifest))
                  for name, keys in signers.items()}
    return policy, {"manifest": manifest, "signatures": signatures}


def _install_verification(page, fixture, packaged, source, expect):
    policy, approval = _release_approval(fixture, packaged, source)
    pin = wallet_update.policy_pin(policy)
    page.locator("#release summary").click()
    page.locator("#release-pin").fill(pin)
    _input(page, "#release-policy", policy)
    _input(page, "#release-approval", approval)
    page.locator("#release-package").set_input_files(packaged)
    page.locator("#release-form button[type=submit]").click()
    expect(page.locator("#release-status")).to_have_text("Quorum signatures and file bytes verified.")
    assert _download(page, "#release-receipt")["sequence"] == 1
    native = wallet_update.verify_first_install(policy, pin, approval, packaged, "web-browser", now=int(time()))
    assert native["sha256"] == sha256(packaged.read_bytes()).hexdigest()
    altered = bytearray(packaged.read_bytes())
    altered[-1] ^= 1
    page.locator("#release-package").set_input_files(
        {"name": packaged.name, "mimeType": "text/html", "buffer": bytes(altered)})
    page.locator("#release-form button[type=submit]").click()
    expect(page.locator("#release-status")).to_have_text("The file bytes differ from the signed release.")
    page.locator("#release summary").click()


def _exercise(root, fixture, local_html, relay_html, source, chromium, resources):
    from playwright.sync_api import expect, sync_playwright

    profile = dict(fixture.profile)
    policy, witnesses = history_renewal._fixture_policy(fixture.ledger.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, fixture.crypto)
    pin = history.policy_digest(policy)
    profile.update(witness_policy=policy, witness_pin=pin)
    bundle_file = root / "browser-bundle.json"

    def bundle():
        chain = fixture.ledger
        timestamp = int(time())
        path = root / f"archive-{chain.height}.jsonl"
        archive.write_archive(path, chain.genesis,
                              [seal["native_block"] for seal in fixture.peers.seals[:chain.height]])
        statement = history.create_statement(path, policy, pin, expected_tip=chain.tip,
                                             issued_at=timestamp, valid_until=timestamp + 900, backend=fixture.crypto)
        signed = history.assemble([history._sign(name, keys, statement, policy, fixture.crypto)
                                  for name, keys in list(witnesses.items())[:policy["witness_threshold"]]])
        wallet.write_json(bundle_file, signed, replace=bundle_file.exists())
        return signed

    first = bundle()
    browser_server = resources.enter_context(submission.AdmissionServer(
        0, SimpleNamespace(current=lambda: fixture.ledger), fixture.pool, submission.PublicSync(bundle=bundle_file),
        browser_access=True))
    server = Thread(target=browser_server.serve_forever, daemon=True)
    server.start()
    resources.callback(browser_server.shutdown)
    origin = f"http://127.0.0.1:{browser_server.server_port}"
    relay_origin = "https://test-relay.example"
    preflight = Request(origin + "/v1/transactions", method="OPTIONS", headers={
        "Origin": "null", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
    })
    with urlopen(preflight, timeout=10) as response:
        assert response.status == 204 and response.headers["Access-Control-Allow-Origin"] == "*"
        assert response.headers.get("Access-Control-Allow-Credentials") is None

    def relay(route):
        request = route.request
        url = urlsplit(request.url)
        destination = origin + url.path + (f"?{url.query}" if url.query else "")
        headers = {"Content-Type": "application/json"} if request.method == "POST" else {}
        forwarded = Request(destination, data=request.post_data_buffer, headers=headers, method=request.method)
        try:
            with urlopen(forwarded, timeout=15) as response:
                route.fulfill(status=response.status, headers=dict(response.headers), body=response.read())
        except HTTPError as response:
            with response:
                route.fulfill(status=response.status, headers=dict(response.headers), body=response.read())

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(chromium) if chromium else None)
        english, french, public = (browser.new_context(locale=locale, offline=offline) for locale, offline in (
            ("en-CA", True), ("fr-CA", True), ("en-CA", False)))
        seen = []
        for context in (english, french):
            context.on("request", lambda request: seen.append(urlsplit(request.url).scheme))
        page = english.new_page()
        page.goto(local_html.as_uri())
        _install_verification(page, fixture, local_html, source, expect)
        _profile(page, profile, "#profile-pin")
        page.locator("#create").click()
        phrase = " ".join(page.locator("#words-display li").all_text_contents())
        assert len(phrase.split(" ")) == 24
        secret = "TEST qualification secrétée"
        page.locator("#create-secret").fill(secret)
        page.locator("#create-confirm").fill(secret)
        page.locator("#backed-up").check()
        page.locator("#create-form button").click()
        card = _download(page, "#receive-card")
        account = wallet_sdk.inspect_receive(card, fixture.ledger, fresh=True)["account"]
        pair = recover_keys(fixture.crypto, phrase, secret, fixture.ledger.chain_id)
        assert candidate_account_id(fixture.ledger.chain_id, pair) == account
        assert card["policy"]["keys"] == {name: item.public_key for name, item in pair.items()}
        assertion = submission.browser_checkpoint(fixture.ledger, first, ["sponsor"])
        _input(page, "#checkpoint-file", assertion)
        page.locator("#checkpoint button").click()
        expect(page.locator("#registration")).to_be_visible()

        intent = wallet_sdk.prepare(fixture.ledger, "sponsor_account", "sponsor",
                                    {"account": account, "amount": 100, "policy": card["policy"]})
        request = intent["request"]
        approved = intent["review"]["request_id"]
        altered = {**request, "anchor": {**request["anchor"], "height": 0}}
        _input(page, "#registration-file", altered)
        page.locator("#registration button[type=submit]").click()
        expect(page.locator("#registration-sign")).to_be_hidden()
        _input(page, "#registration-file", request)
        page.locator("#registration button[type=submit]").click()
        proof = _download(page, "#registration-sign")
        fragments = [wallet_sdk._fragment(fixture.ledger, request, approved, item, "authorize")
                     for item in fixture.keys["sponsor"].values()]
        signed = wallet_sdk.assemble(fixture.ledger, request, approved, [*proof, *fragments])
        fixture.pool.submit(signed["envelope"], fixture.ledger)
        registration = fixture.wait_receipt(signed["id"])
        assert fixture.ledger.state["accounts"][account]["balance"] == 100
        bundle()
        english.close()

        public.route(relay_origin + "/**", relay)
        transport = public.new_page()
        transport.goto(relay_html.as_uri())
        _profile(transport, profile, "#pin")
        expect(transport.locator("#actions")).to_be_visible()
        transport.locator("#gateway").fill(relay_origin)
        transport.locator("#accounts").fill(account + " recipient")
        proofs = _download(transport, "#proof button")
        assert proofs["checkpoint"]["statement"]["height"] == registration["included_height"]
        recovered = french.new_page()
        recovered.goto(local_html.as_uri())
        _profile(recovered, profile, "#profile-pin")
        recovered.locator("#recover").click()
        recovered.locator("#words-input").fill(phrase)
        recovered.locator("#recover-secret").fill("TEST un autre secret")
        recovered.locator("#recover-form button").click()
        _input(recovered, "#checkpoint-file", proofs)
        recovered.locator("#checkpoint button").click()
        expect(recovered.locator("#payment")).to_be_hidden()
        expect(recovered.locator("#match-status")).to_contain_text("ne correspondent")
        recovered.locator("#lock").click()
        recovered.locator("#recover").click()
        recovered.locator("#words-input").fill(phrase)
        recovered.locator("#recover-secret").fill(secret)
        recovered.locator("#recover-form button").click()

        tampered = deepcopy(proofs)
        tampered["accounts"][0]["record"]["manifest"]["count"] += 1
        _input(recovered, "#checkpoint-file", tampered)
        recovered.locator("#checkpoint button").click()
        expect(recovered.locator("#wallet-status")).to_contain_text("diffère")
        _input(recovered, "#checkpoint-file", proofs)
        recovered.locator("#checkpoint button").click()
        expect(recovered.locator("#balance")).to_have_text("100 TEST")
        recovered.locator("#recipient").fill("recipient")
        recovered.locator("#amount").fill("31")
        recovered.locator("#transfer button").click()
        expect(recovered.locator("#review-total")).to_have_text("40 TEST")
        item = _download(recovered, "#sign")
        identity = submission.transaction_id(item)
        _input(transport, "#envelope", item)
        transport.locator("#payment button").click()
        transport.locator("#submit").click()
        expect(transport.locator("#receipt-id")).to_have_text(identity)
        certified = fixture.wait_receipt(identity)
        assert fixture.ledger.state["accounts"][account]["balance"] == 60
        assert all(scheme in {"file", "blob", "data"} for scheme in seen)
        browser.close()

    replay = root / "independent-replay.jsonl"
    archive.write_archive(replay, fixture.ledger.genesis, [s["native_block"] for s in fixture.peers.seals])
    verified = archive.verify_archive(replay, expected_chain_id=fixture.ledger.chain_id,
                                     expected_tip=fixture.ledger.tip, crypto=fixture.crypto)
    assert verified.height == certified["included_height"]
    return {"test_chain": verified.chain_id, "height": verified.height, "tip": verified.tip,
            "registration": registration, "certified_payment": certified, "balance": 60,
            "local_signer_http_requests": 0, "languages": ["en-CA", "fr-CA"]}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--wallet", type=Path, required=True)
    parser.add_argument("--relay", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--chromium", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source):
        parser.error("provide the exact 40-character source used to build the browser artifacts")
    with TemporaryDirectory(prefix="sovereign-browser-") as directory, ExitStack() as resources:
        root = Path(directory)
        receipt = _exercise(root, JourneyNetwork(root, resources), args.wallet.resolve(),
                            args.relay.resolve(), args.source, args.chromium, resources)
    receipt["source"] = args.source
    receipt["wallet_sha256"] = sha256(args.wallet.read_bytes()).hexdigest()
    receipt["relay_sha256"] = sha256(args.relay.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
