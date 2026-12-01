"""Bounded public standards and advisory observations without repository access."""

from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .research_storage import directory, retain, retain_bytes, retained, sha256

PUBLIC_SOURCES = {
    "nist_fips_204": "https://csrc.nist.gov/pubs/fips/204/final",
    "nist_fips_205": "https://csrc.nist.gov/pubs/fips/205/final",
    "nist_ir_8610": "https://csrc.nist.gov/pubs/ir/8610/final",
    "nist_sp_800_208": "https://csrc.nist.gov/pubs/sp/800/208/final",
    "ietf_composite_signatures": "https://datatracker.ietf.org/doc/rfc10073/",
    "ietf_scitt_mmr_receipts": "https://datatracker.ietf.org/doc/draft-ietf-scitt-receipts-mmr-profile/",
    "nist_ir_8547": "https://csrc.nist.gov/pubs/ir/8547/final",
    "nist_pq_signatures_round_3": "https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures",
    "openssl_35_advisories": "https://openssl-library.org/news/vulnerabilities-3.5/index.html",
    "debian_openssl_advisories": "https://security-tracker.debian.org/tracker/source-package/openssl",
    "cirg_statement_001": "https://cirg.org/statements/1/",
    "nanoda_publisher_ref": "https://api.github.com/repos/ammkrn/nanoda_lib/git/ref/heads/master",
    "lean_exporter_publisher_ref": "https://api.github.com/repos/leanprover/lean4export/git/ref/heads/master",
    "lean_publisher_release": "https://api.github.com/repos/leanprover/lean4/releases/latest",
    "openssl_publisher_releases": "https://api.github.com/repos/openssl/openssl/releases?per_page=20",
    "libsodium_publisher_release": "https://api.github.com/repos/jedisct1/libsodium/releases/latest",
    "anthropic_lattice_readme": "https://raw.githubusercontent.com/anthropics/formal-math/main/lattices/README.md",
}
MAX_SOURCE_BYTES = 768 * 1024
SOURCE_SCHEMA = "cryptogenesis.research.source-observations.v1"


class NoRedirect(HTTPRedirectHandler):
    """The observation pass follows only exact predeclared URLs."""

    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def fetch_public_source(url, *, loopback_proxy_port=None):
    if url not in PUBLIC_SOURCES.values():
        raise ValueError("source is outside the research allowlist")
    proxies = {}
    if loopback_proxy_port is not None:
        if type(loopback_proxy_port) is not int or not 1 <= loopback_proxy_port <= 65535:
            raise ValueError("expected a loopback HTTPS tunnel port in 1..65535")
        # An explicit HTTPS CONNECT tunnel retains origin TLS and the redirect policy.
        proxies["https"] = f"http://127.0.0.1:{loopback_proxy_port}"
    opener = build_opener(ProxyHandler(proxies), NoRedirect())
    request = Request(url, headers={"User-Agent": "CRYPTOGENESIS-public-source-observer/1.0"})
    try:
        with opener.open(request, timeout=10) as response:
            data = response.read(MAX_SOURCE_BYTES + 1)
    except HTTPError as error:
        error.close()
        return {"status": "unavailable", "error": f"HTTP {error.code}"}
    except (OSError, URLError):
        return {"status": "unavailable", "error": "HTTPS retrieval did not complete"}
    if not data or len(data) > MAX_SOURCE_BYTES:
        return {"status": "unavailable", "error": "response is empty or exceeds the source budget"}
    return {"status": "observed", "sha256": sha256(data), "bytes": len(data), "_payload": data}


def observe_sources(state, previous=None, *, fetch=fetch_public_source):
    store = directory(state) / "source-observations"
    earlier = retained(store, previous) if previous is not None else None
    if earlier is not None and (
        type(earlier) is not dict or earlier.get("schema") != SOURCE_SCHEMA
        or type(earlier.get("sources")) is not dict
    ):
        raise ValueError("previous receipt is not a source observation")
    known = earlier["sources"] if earlier is not None else {}
    observed = {}
    for identifier, url in PUBLIC_SOURCES.items():
        observation = dict(fetch(url))
        # Historical records and offline fetch providers may carry only a digest.
        payload = observation.pop("_payload", None)
        if payload is not None:
            if (type(payload) is not bytes or not 1 <= len(payload) <= MAX_SOURCE_BYTES
                    or observation["status"] != "observed" or observation["bytes"] != len(payload)
                    or observation["sha256"] != sha256(payload)):
                raise ValueError("observed public source differs from its declared size or digest")
            observation["payload_sha256"] = retain_bytes(Path(state) / "source-bodies", payload)
        previous_row = known.get(identifier, {})
        if previous_row.get("url") != url:
            previous_row = {}
        if previous_row.get("status") == "observed":
            last_seen_hash = previous_row.get("sha256")
            last_seen_receipt = previous
        else:
            last_seen_hash = previous_row.get("last_observed_sha256")
            last_seen_receipt = previous_row.get("last_observed_receipt")
        if observation["status"] != "observed":
            change = "unavailable"
        elif last_seen_hash is None:
            change = "first_observation"
        elif observation["sha256"] == last_seen_hash:
            change = "same_bytes"
        else:
            change = "review_source_change"
        observed[identifier] = {"url": url, **observation, "change": change}
        if last_seen_hash:
            observed[identifier].update(last_observed_sha256=last_seen_hash,
                                        last_observed_receipt=last_seen_receipt)

    result = {
        "schema": SOURCE_SCHEMA,
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "prior_receipt": previous,
        "sources": observed,
        "authority": "Public source byte observations for human review. No release or signing authority.",
    }
    result["receipt_sha256"] = retain(store, result)
    return result
