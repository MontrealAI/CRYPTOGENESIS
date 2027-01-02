"""Qualify the browser wallet and public relay on a disposable native TEST network."""

from argparse import ArgumentParser
from contextlib import ExitStack
from copy import deepcopy
from hashlib import sha256
from itertools import islice
from pathlib import Path
import re
from subprocess import run
from tempfile import TemporaryDirectory
from threading import Thread
from time import time
from types import SimpleNamespace
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import json
import ssl

from cryptogenesis import archive, history, history_renewal, ledger, submission, wallet, wallet_sdk, wallet_update
from cryptogenesis import enrollment_gateway, wallet_enrollment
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


def _exercise(root, fixture, args, resources):
    from playwright.sync_api import expect, sync_playwright

    profile = dict(fixture.profile)
    policy, witnesses = history_renewal._fixture_policy(fixture.ledger.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, fixture.crypto)
    pin = history.policy_digest(policy)
    profile.update(witness_policy=policy, witness_pin=pin)
    profile_commitment = profile_pin(profile)
    local_html, relay_html = args.wallet.resolve(), args.relay.resolve()
    if args.bind_profile:
        profile_file = root / "public-network.json"
        profile_file.write_bytes(canonical(profile))
        output = root / "bound-release"
        browser_src = Path(__file__).resolve().parents[1] / "wallet-adapters" / "browser"
        run(["node", "build.mjs", str(output), "--profile", str(profile_file), "--profile-pin", profile_commitment],
            cwd=browser_src, check=True)
        local_html, relay_html = output / local_html.name, output / relay_html.name
    bundle_file = root / "browser-bundle.json"
    proof_seals = root / "browser-seals"
    proof_seals.mkdir(mode=0o700)

    def bundle():
        chain = fixture.ledger
        timestamp = int(time())
        path = root / f"archive-{chain.height}.jsonl"
        seals = fixture.peers.seals[:chain.height]
        for height, seal in enumerate(seals, 1):
            destination = proof_seals / f"{height:08d}.json"
            if not destination.exists():
                wallet.write_json(destination, seal)
        archive.write_archive(path, chain.genesis, [seal["native_block"] for seal in seals])
        statement = history.create_statement(path, policy, pin, expected_tip=chain.tip,
                                             issued_at=timestamp, valid_until=timestamp + 900, backend=fixture.crypto)
        signed = history.assemble([history._sign(name, keys, statement, policy, fixture.crypto)
                                  for name, keys in list(witnesses.items())[:policy["witness_threshold"]]])
        wallet.write_json(bundle_file, signed, replace=bundle_file.exists())
        return path, signed

    def advance_to(height):
        while fixture.ledger.height < height:
            next_height = fixture.ledger.height + 1
            payment = fixture.payment("sponsor", "recipient", 1)
            queued = fixture.pool.submit(payment, fixture.ledger)
            assert queued["state"] == "queued"
            assert fixture.wait_receipt(queued["id"])["included_height"] == next_height

    bundle()
    issuer = wallet.new_keys(fixture.crypto, ledger.PQ_ONLY_ALGORITHMS)
    sponsor_policy = {
        "schema": wallet_enrollment.POLICY, "chain_id": fixture.ledger.chain_id, "sponsor": "sponsor",
        "issuer": ledger.make_policy(issuer.values()), "amount": 100,
        "fee_limit": fixture.ledger.genesis["native_fees"]["registration"],
        "budget": 100 + fixture.ledger.genesis["native_fees"]["registration"],
        "valid_until": fixture.ledger.height + 20,
    }
    enrollment_pin = wallet_enrollment.policy_pin(sponsor_policy)

    def sponsor_fragments(chain, request, approved):
        return [wallet_sdk._fragment(chain, request, approved, item, "authorize")
                for item in fixture.keys["sponsor"].values()]

    # Issuer authorizes the one exact TEST policy once, outside request handling.
    authority_statement=wallet_enrollment.open_authority_statement(fixture.ledger,sponsor_policy)
    authority={"statement":authority_statement,
               "signatures":wallet.sign_message(fixture.crypto,issuer,wallet_enrollment.open_authority_message(authority_statement))}
    offline_authority_signatures=1
    broker = wallet_enrollment.SponsoredEnrollment(
        root / "enrollment", sponsor_policy, enrollment_pin, fixture.pool, sponsor_fragments,
        open_test_authority=authority,
    )
    assert broker.activate_open_test_authority(fixture.ledger) == sponsor_policy["valid_until"]
    browser_server = resources.enter_context(enrollment_gateway.EnrollmentGateway(
        0, SimpleNamespace(current=lambda: fixture.ledger), broker,
        submission.PublicSync(bundle=bundle_file, seals=proof_seals),
    ))
    # Test harness only: bind the exact existing gateway to disposable loopback TLS.
    cert, key = root / "local-test-cert.pem", root / "local-test-key.pem"
    run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-sha256", "-days", "1",
         "-nodes", "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
         "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
    tls_server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls_server.load_cert_chain(cert, key)
    browser_server.socket = tls_server.wrap_socket(browser_server.socket, server_side=True)
    tls_client = ssl.create_default_context(cafile=str(cert))
    server = Thread(target=browser_server.serve_forever, daemon=True)
    server.start()
    resources.callback(browser_server.shutdown)
    origin = f"https://127.0.0.1:{browser_server.server_port}"
    relay_origin = origin
    for path in ("/v1/transactions", enrollment_gateway.OFFER_PATH, enrollment_gateway.COMPLETE_PATH, enrollment_gateway.OPEN_PATH):
        preflight = Request(origin + path, method="OPTIONS", headers={
            "Origin": "null", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type",
        })
        with urlopen(preflight, timeout=10, context=tls_client) as response:
            assert response.status == 204 and response.headers["Access-Control-Allow-Origin"] == "*"
            assert response.headers.get("Access-Control-Allow-Credentials") is None

    submitted = []
    pending_replies = []

    def relay(route):
        request = route.request
        url = urlsplit(request.url)
        destination = origin + url.path + (f"?{url.query}" if url.query else "")
        headers = {"Content-Type": "application/json"} if request.method == "POST" else {}
        forwarded = Request(destination, data=request.post_data_buffer, headers=headers, method=request.method)
        payment = request.method == "POST" and url.path == "/v1/transactions"
        if payment:
            # Count requests before delivery. Failed and duplicate POSTs also count.
            submitted.append(sha256(request.post_data_buffer).hexdigest())
        try:
            with urlopen(forwarded, timeout=15) as response:
                if payment and args.interruption:
                    admission = loads(response.read())
                    assert admission["state"] == "queued" and admission["id"] == submitted[-1]
                    pending_replies.append(route)
                    return
                route.fulfill(status=response.status, headers=dict(response.headers), body=response.read())
        except HTTPError as response:
            with response:
                route.fulfill(status=response.status, headers=dict(response.headers), body=response.read())

    with sync_playwright() as playwright:
        browser = getattr(playwright, args.engine).launch(executable_path=str(args.chromium) if args.chromium else None)
        english = browser.new_context(locale="en-CA", offline=args.engine != "webkit")
        french = browser.new_context(locale="fr-CA", offline=args.engine != "webkit")
        observer = browser.new_context(locale="en-CA", offline=args.engine != "webkit")
        public = browser.new_context(locale="en-CA", ignore_https_errors=True)
        seen = []
        for context in (english, french, observer):
            if args.engine == "webkit":
                # Playwright's WebKit offline flag stops file navigation as well.
                context.route(re.compile(r"^https?://"), lambda route: route.abort("internetdisconnected"))
            context.on("request", lambda request: seen.append(urlsplit(request.url).scheme))
        if args.bind_profile:
            altered = root / "different-network.html"
            other = ("1" if profile_commitment[0] == "0" else "0") + profile_commitment[1:]
            altered.write_bytes(local_html.read_bytes().replace(
                f'data-pin="{profile_commitment}"'.encode(), f'data-pin="{other}"'.encode(), 1))
            blocked = english.new_page()
            blocked.goto(altered.as_uri())
            expect(blocked.locator("#wallet-status")).to_be_visible()
            expect(blocked.locator("#create")).to_be_hidden()
            blocked.close()
        page = english.new_page()
        page.goto(local_html.as_uri())
        _install_verification(page, fixture, local_html, args.source, expect)
        if args.bind_profile:
            expect(page.locator("#network")).to_be_hidden()
        else:
            _profile(page, profile, "#profile-pin")
        expect(page.locator("#create")).to_be_visible()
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
        # Resume in French before the sponsor issues its first authorization.
        page.close()
        page = french.new_page()
        page.goto(local_html.as_uri())
        if not args.bind_profile:
            _profile(page, profile, "#profile-pin")
        page.locator("#recover").click()
        page.locator("#words-input").fill(phrase)
        page.locator("#recover-secret").fill(secret)
        page.locator("#recover-form button").click()
        expect(page.locator("html")).to_have_attribute("lang", "fr")
        assert _download(page, "#receive-card") == card
        expect(page.locator("#registration")).to_be_visible()
        expect(page.locator("#payment")).to_be_hidden()

        assert not args.interruption, "use original exact driver for interruption fixture"
        direct_requests = []
        def observe_direct(req):
            direct_requests.append(req.url)
            if req.method == "POST" and req.url == relay_origin + "/v1/transactions":
                submitted.append(sha256(req.post_data_buffer).hexdigest())
        public.on("request", observe_direct)
        transport = public.new_page()
        transport.goto(relay_html.as_uri())
        if args.bind_profile:
            expect(transport.locator("#network")).to_be_hidden()
        else:
            _profile(transport, profile, "#pin")
        expect(transport.locator("#actions")).to_be_visible()
        transport.locator("#gateway").fill(relay_origin)
        statement = {"schema": wallet_enrollment.GRANT, "policy": enrollment_pin,
                     "card": card["fingerprint"], "valid_until": sponsor_policy["valid_until"]}
        grant = {"statement": statement,
                 "signatures": wallet.sign_message(fixture.crypto, issuer, wallet_enrollment.grant_message(statement))}
        _input(transport, "#enrollment-card", card)
        _input(transport, "#enrollment-grant", {**grant, "statement": {**statement, "card": "0" * 96}})
        transport.locator("#enrollment-offer button").click()
        expect(transport.locator("#status")).to_contain_text("did not accept")
        expect(transport.locator("#enrollment-complete")).to_be_hidden()
        # Ordinary participant does not receive or upload a funding invitation file.
        transport.locator("#enrollment-grant").set_input_files([])
        expect(transport.locator("#get-enrollment")).to_have_text("Get TEST")
        transport.locator("#language").select_option("fr")
        expect(transport.locator("#get-enrollment")).to_have_text("Recevoir des TEST")
        transport.locator("#language").select_option("en")
        # Refuse malformed or arbitrary identity cards without asking issuer.
        bad_card = wallet_sdk.receive_card(fixture.ledger.chain_id, "not-the-key-derived-account", card["policy"])
        bad = Request(origin + enrollment_gateway.OPEN_PATH, method="POST",
                      headers={"Content-Type":"application/json"}, data=canonical({"card":bad_card}))
        try:
            urlopen(bad, timeout=10, context=tls_client)
        except HTTPError as error:
            assert error.code == 400
        else:
            raise AssertionError("arbitrary identity received open grant")
        assert offline_authority_signatures == 1
        offer = _download(transport, "#enrollment-offer button")
        assert offline_authority_signatures == 1
        altered = deepcopy(offer)
        altered["request"]["anchor"]["height"] = 0
        _input(page, "#registration-file", altered)
        page.locator("#registration button[type=submit]").click()
        expect(page.locator("#wallet-status")).to_have_class(re.compile(r"\berror\b"))
        expect(page.locator("#registration-sign")).to_be_hidden()
        _input(page, "#registration-file", offer)
        page.locator("#registration button[type=submit]").click()
        proof = _download(page, "#registration-sign")
        _input(transport, "#enrollment-proof", proof)
        transport.locator("#enrollment-complete button").click()
        expect(transport.locator("#receipt-id")).to_be_visible()
        registration = fixture.wait_receipt(transport.locator("#receipt-id").text_content())
        assert fixture.ledger.state["accounts"][account]["balance"] == 100
        bundle()
        page.close()
        english.close()

        with transport.expect_response(lambda response: response.url.endswith(enrollment_gateway.OPEN_PATH)) as retried:
            transport.locator("#enrollment-offer button").click()
        assert retried.value.status == 200
        expect(transport.locator("#receipt-id")).to_have_text(registration["id"])
        expect(transport.locator("#receipt-id")).to_be_visible()
        assert fixture.ledger.height == registration["included_height"]
        assert offline_authority_signatures == 1  # same static permission, no request signer
        # A distinct real browser wallet must be refused before issuer signing
        # once the exact fixture's sponsor principal+fee budget is exhausted.
        other_context = browser.new_context(locale="en-CA", offline=True)
        other_context.on("request", lambda req: seen.append(urlsplit(req.url).scheme))
        other = other_context.new_page()
        other.goto(local_html.as_uri())
        _profile(other, profile, "#profile-pin")
        other.locator("#create").click()
        other.locator("#backed-up").check()
        other.locator("#create-form button").click()
        other_card = _download(other, "#receive-card")
        assert other_card["account"] != account
        other_context.close()
        other_relay = public.new_page()
        other_relay.goto(relay_html.as_uri())
        _profile(other_relay, profile, "#pin")
        other_relay.locator("#gateway").fill(relay_origin)
        _input(other_relay, "#enrollment-card", other_card)
        expect(other_relay.locator("#get-enrollment")).to_have_text("Get TEST")
        before = fixture.ledger.height
        other_relay.locator("#get-enrollment").click()
        expect(other_relay.locator("#status")).to_contain_text("did not accept")
        expect(other_relay.locator("#enrollment-complete")).to_be_hidden()
        assert fixture.ledger.height == before and offline_authority_signatures == 1
        other_relay.close()
        expect(transport.locator("#receipt-id")).to_be_visible()
        retry = Request(origin + enrollment_gateway.OFFER_PATH, method="POST",
                        headers={"Content-Type": "application/json"}, data=canonical({"card": card, "grant": grant}))
        with urlopen(retry, timeout=10, context=tls_client) as response:
            assert loads(response.read()) == {"schema": enrollment_gateway.RETRY, "receipt": registration}
        transport.locator("#accounts").fill(account + " recipient")
        proofs = _download(transport, "#proof button")
        assert proofs["checkpoint"]["statement"]["height"] == registration["included_height"]
        recovered = french.new_page()
        recovered.goto(local_html.as_uri())
        if args.bind_profile:
            expect(recovered.locator("#network")).to_be_hidden()
        else:
            _profile(recovered, profile, "#profile-pin")
        expect(recovered.locator("#recover")).to_be_visible()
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
        fixture.deliver.clear()
        if args.interruption:
            def open_relay():
                tab = public.new_page()
                tab.goto(relay_html.as_uri())
                if not args.bind_profile:
                    _profile(tab, profile, "#pin")
                tab.locator("#gateway").fill(relay_origin)
                _input(tab, "#envelope", item)
                tab.locator("#payment button").click()
                return tab

            rival = open_relay()
            for tab in (transport, rival):
                expect(tab.locator("#submit")).to_be_visible()
            # Two already-reviewed tabs compete for the same slot. The gateway
            # admits the winner but the relay never receives its HTTP response.
            with transport.expect_request(relay_origin + "/v1/transactions"):
                transport.locator("#submit").click()
            expect(transport.locator("#status")).to_contain_text("Sending.")
            rival.locator("#submit").click()
            expect(rival.locator("#status")).to_contain_text("No new payment")
            expect(rival.locator("#receipt-id")).to_have_text(identity)
            assert submitted == [identity] and len(pending_replies) == 1
            pending_replies.pop().abort("connectionclosed")
            expect(transport.locator("#status")).to_contain_text("Submission unconfirmed")
            expect(transport.locator("#receipt-id")).to_have_text(identity)
            transport.close()
            rival.close()
            transport = open_relay()
            transport.locator("#language").select_option("fr")
            expect(transport.locator("#receipt-id")).to_have_text(identity)
            expect(transport.locator("#submit")).to_be_hidden()
            expect(transport.locator("#status")).to_contain_text("Aucun nouvel envoi")
            transport.locator("#language").select_option("en")
        else:
            transport.locator("#submit").click()
            expect(transport.locator("#receipt-id")).to_have_text(identity)
            expect(transport.locator("#status")).to_have_text(
                "The gateway reported acceptance. Check a certified receipt for settlement.")
        assert fixture.pool.receipt(identity)["state"] == "queued"
        pending_or_aged_out = "No recent witnessed proof is available. Try again after the payment is certified."
        transport.locator("#settlement button").click()
        expect(transport.locator("#status")).to_have_text(pending_or_aged_out)
        fixture.deliver.set()
        certified = fixture.wait_receipt(identity)
        assert fixture.ledger.state["accounts"][account]["balance"] == 60
        advance_to(certified["included_height"] + 1)
        bundle()
        expect(transport.locator("#settlement-id")).to_have_value(identity)
        proof = _download(transport, "#settlement button")
        expect(transport.locator("#status")).to_have_text("Witnessed transaction inclusion verified.")
        # Fresh browser profile with no IndexedDB from the original relay.
        fresh_public = browser.new_context(locale="fr-CA", ignore_https_errors=True)
        fresh_public.on("request", observe_direct)
        fresh_relay = fresh_public.new_page()
        fresh_relay.goto(relay_html.as_uri())
        _profile(fresh_relay, profile, "#pin")
        fresh_relay.locator("#gateway").fill(relay_origin)
        fresh_relay.locator("#settlement-id").fill(identity)
        fresh_proof = _download(fresh_relay, "#settlement button")
        assert fresh_proof == proof
        expect(fresh_relay.locator("#status")).to_have_text("Inclusion de la transaction attestée et vérifiée.")
        fresh_public.close()
        # Recover the same participant in an entirely fresh offline signer context.
        fresh_wallet = browser.new_context(locale="fr-CA", offline=True)
        fresh_wallet.on("request", lambda req: seen.append(urlsplit(req.url).scheme))
        fresh_page = fresh_wallet.new_page()
        fresh_page.goto(local_html.as_uri())
        _profile(fresh_page, profile, "#profile-pin")
        fresh_page.locator("#recover").click()
        fresh_page.locator("#words-input").fill(phrase)
        fresh_page.locator("#recover-secret").fill(secret)
        fresh_page.locator("#recover-form button").click()
        assert _download(fresh_page, "#receive-card") == card
        fresh_page.locator("#settlement-id").fill(identity)
        _input(fresh_page, "#settlement-file", fresh_proof)
        fresh_page.locator("#settlement button").click()
        expect(fresh_page.locator("#wallet-status")).to_have_text("Inclusion de la transaction attestée et vérifiée.")
        fresh_wallet.close()
        assert submitted == [identity]
        assert all(urlsplit(u).scheme in {"file","blob","data"} or u.startswith(relay_origin + "/") for u in direct_requests)
        assert any(u.startswith(relay_origin + "/v1/") for u in direct_requests)
        assert len(proof["blocks"]) == 2
        assert proof["blocks"][-1]["height"] == certified["included_height"]
        recent_time = int(time())
        recent_anchor, _ = history.authenticate(policy, pin, proof["checkpoint"],
            at_unix=recent_time, backend=fixture.crypto)
        if args.public_evidence:
            args.public_evidence.mkdir(mode=0o700)
            for name, value in (("profile", profile), ("settlement", proof), ("registration", registration),
                                ("receipt", certified)):
                wallet.write_json(args.public_evidence / (name + ".json"), value)
            # Save only certified public evidence, never recovery material or a signing journal.
            (args.public_evidence / "blocks.jsonl").write_bytes(
                (root / f"archive-{fixture.ledger.height}.jsonl").read_bytes())
        public.set_offline(True)
        tampered = deepcopy(proof)
        tampered["blocks"][-1]["transactions"][0]["body"]["payload"]["amount"] = 32
        _input(recovered, "#settlement-file", tampered)
        recovered.locator("#settlement button").click()
        expect(recovered.locator("#wallet-status")).to_have_class(re.compile(r"\berror\b"))
        _input(recovered, "#settlement-file", proof)
        recovered.locator("#settlement button").click()
        expect(recovered.locator("#wallet-status")).to_have_text("Inclusion de la transaction attestée et vérifiée.")

        recipient = observer.new_page()
        recipient.goto(local_html.as_uri())
        if not args.bind_profile:
            _profile(recipient, profile, "#profile-pin")
        expect(recipient.locator("#create")).to_be_visible()
        recipient.locator("#settlement-id").fill(identity)
        _input(recipient, "#settlement-file", proof)
        recipient.locator("#settlement button").click()
        expect(recipient.locator("#wallet-status")).to_have_text("Witnessed transaction inclusion verified.")

        public.set_offline(False)
        advance_to(certified["included_height"] + submission.MAX_SETTLEMENT_BLOCKS)
        replay, archived_witness = bundle()
        transport.locator("#settlement button").click()
        expect(transport.locator("#status")).to_have_text(pending_or_aged_out)
        transport.locator("#language").select_option("fr")
        transport.locator("#settlement button").click()
        expect(transport.locator("#status")).to_have_text(
            "Aucune preuve récente n’est disponible. Réessayez après la certification du paiement.")
        assert submitted == [identity]
        assert all(scheme in {"file", "blob", "data"} for scheme in seen)
        browser.close()

    archive_time = int(time())
    verified, anchor = history.verify_history(replay, policy, pin, archived_witness,
        at_unix=archive_time, previous=recent_anchor, backend=fixture.crypto)
    assert verified.height == certified["included_height"] + submission.MAX_SETTLEMENT_BLOCKS
    assert verified.state["accounts"][account]["balance"] == 60
    # The already verified archive starts with its header and has one block per following line.
    with replay.open("rb") as stream:
        archived_block = loads(next(islice(stream, certified["included_height"], None)))
    assert ledger.block_id(archived_block["body"]) == certified["included_block"]
    assert item in archived_block["body"]["transactions"]
    def supply(chain):
        return sum(row["balance"] for row in chain.state["accounts"].values())

    assert supply(verified) == supply(fixture.initial)
    assert verified.state["accounts"][account]["nonce"] == 1
    if args.public_evidence:
        # Retain the complete late archive and native round evidence after the
        # browser inclusion window closes. Never include the signers or journals.
        public = args.public_evidence
        wallet.write_json(public / "checkpoint-15.json", archived_witness)
        with (public / "blocks-15.jsonl").open("xb") as out:
            out.write(replay.read_bytes())
        (public / "rounds").mkdir(mode=0o700)
        for height in range(1, verified.height + 1):
            wallet.write_json(public / "rounds" / f"{height:08d}.json", fixture.peers.seals[height - 1])

    return {"submitted_ids": submitted, "supply_before": supply(fixture.initial), "supply_after": supply(verified),
            "recent_verified_at": recent_time, "archive_verified_at": archive_time,
            "interrupted_payment": args.interruption, "competing_tabs": 2 if args.interruption else 1,
            "certificate_fixture": args.certificate_fixture, "profile_pin": profile_commitment,
            "offline_receipt_checks": True, "payment_proof_sha256": sha256(canonical(proof)).hexdigest(),
            "test_chain": verified.chain_id, "height": verified.height, "tip": verified.tip,
            "registration": registration, "certified_payment": certified, "balance": 60,
            "enrollment_policy": enrollment_pin, "recovered_before_enrollment": True,
            "public_enrollment_retry": True, "invalid_enrollment_grant_refused": True,
            "independent_browser_settlement": True, "altered_settlement_refused": True,
            "queued_submission_distinguished_from_settlement": True,
            "recipient_verified_without_signing_keys": True,
            "delayed_proof_checkpoint_height": proof["checkpoint"]["statement"]["height"],
            "aged_out_archive_verification": {"browser_proof_unavailable": True,
                "included_block": certified["included_block"], "witnessed_tip": anchor["block_id"],
                "archive_sha256": sha256(replay.read_bytes()).hexdigest()},
            "enrollment_transport": "direct Chromium fetch to actual loopback HTTPS gateway (disposable self-signed local test certificate)", "fresh_relay_and_wallet_context_recovery": True, "open_test_grant": True, "offline_issuer_authority_signatures":1, "per_request_issuer_signatures":0, "public_invite_file_required": False, "open_grant_budget_refusal": True, "one_native_registration": True,
            "local_signer_http_requests": 0, "languages": ["en-CA", "fr-CA"], "engine": args.engine,
            "bundled_network_profile": args.bind_profile,
            "wallet_sha256": sha256(local_html.read_bytes()).hexdigest(),
            "relay_sha256": sha256(relay_html.read_bytes()).hexdigest()}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--public-evidence", type=Path,
                        help="create a new directory for just the public TEST profile, receipts, proof and archive")
    parser.add_argument("--interruption", action="store_true",
                        help="race two reviewed TEST envelopes, drop the response and verify from a reopened relay")
    parser.add_argument("--certificate-fixture", action="store_true",
                        help="use in-process native TEST seals instead of separate TLS peer processes")
    parser.add_argument("--wallet", type=Path, required=True)
    parser.add_argument("--relay", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--engine", choices=("chromium", "firefox", "webkit"), default="chromium")
    parser.add_argument("--chromium", type=Path)
    parser.add_argument("--bind-profile", action="store_true", help="build and test the embedded public fixture profile")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source):
        parser.error("provide the exact 40-character source used to build the browser artifacts")
    if args.chromium and args.engine != "chromium":
        parser.error("--chromium requires the Chromium engine")
    with TemporaryDirectory(prefix="sovereign-browser-") as directory, ExitStack() as resources:
        root = Path(directory)
        receipt = _exercise(root, JourneyNetwork(root, resources, in_process=args.certificate_fixture), args, resources)
    receipt["source"] = args.source
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
