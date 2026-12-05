"""Admit one exact valueless ceremony source using read-only GitHub metadata."""

import argparse
import http.client
import json
import os
from pathlib import Path
import re
import sys


COMMIT = re.compile(r"[a-f0-9]{40}")
REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
MAX_METADATA_BYTES = 2 * 1024 * 1024
PUSH_OR_DISPATCH = {"push", "workflow_dispatch"}


class AdmissionError(ValueError):
    """Fail the admission job with a machine-readable disposition."""

    def __init__(self, disposition, reason):
        super().__init__(reason)
        self.disposition = disposition


def valid_repository(value):
    return (isinstance(value, str) and REPOSITORY.fullmatch(value) is not None
            and value.split("/", 1)[1] not in (".", ".."))


def read_document(stream):
    document = stream.read(MAX_METADATA_BYTES + 1)
    if len(document) > MAX_METADATA_BYTES:
        raise ValueError("metadata exceeds the qualification limit")
    value = json.loads(document)
    if not isinstance(value, dict):
        raise ValueError("metadata must be an object")
    return value


def pull_request(repository, number, token):
    if not token:
        raise AdmissionError("API_UNAVAILABLE", "read-only GitHub token unavailable")
    connection = http.client.HTTPSConnection("api.github.com", timeout=15)
    try:
        connection.request("GET", f"/repos/{repository}/pulls/{number}", headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "User-Agent": "sovereign-ceremony-source-admission",
            "X-GitHub-Api-Version": "2022-11-28",
        })
        with connection.getresponse() as response:
            if response.status != 200:
                raise AdmissionError("API_UNAVAILABLE", f"GitHub pull request lookup HTTP {response.status}")
            return read_document(response)
    except AdmissionError:
        raise
    except (OSError, ValueError, http.client.HTTPException) as error:
        raise AdmissionError("API_UNAVAILABLE", "GitHub pull request metadata unavailable or malformed") from error
    finally:
        connection.close()


def pull_identity(record):
    base = record["base"]["repo"]["full_name"]
    head = record["head"]["repo"]["full_name"]
    ref = record["head"]["ref"]
    sha = record["head"]["sha"]
    if (type(record["number"]) is not int or record["number"] < 1
            or not valid_repository(base) or not valid_repository(head)
            or not isinstance(ref, str) or not ref
            or not isinstance(sha, str) or COMMIT.fullmatch(sha) is None):
        raise ValueError("invalid pull request identity")
    return record["number"], base.lower(), head.lower(), ref, sha


def admit(environ, checkout, fetch=pull_request):
    event = environ.get("GITHUB_EVENT_NAME")
    repository = environ.get("GITHUB_REPOSITORY")
    source = environ.get("CEREMONY_HEAD")
    if not valid_repository(repository) or not isinstance(source, str) or COMMIT.fullmatch(source) is None:
        raise AdmissionError("INVALID_SOURCE", "missing exact source or repository")
    if checkout != source:
        raise AdmissionError("INVALID_SOURCE", "checkout differs from the triggering source")
    result = {"disposition": "ADMITTED", "event": event, "source": source}
    if event in PUSH_OR_DISPATCH:
        if environ.get("GITHUB_SHA") != source:
            raise AdmissionError("INVALID_SOURCE", "push or manual source differs from the triggering SHA")
        return result
    if event != "pull_request":
        raise AdmissionError("INVALID_SOURCE", "unsupported ceremony trigger")

    try:
        with Path(environ["GITHUB_EVENT_PATH"]).open("rb") as stream:
            trigger = read_document(stream)
        number, base, head, ref, triggered = pull_identity(trigger["pull_request"])
        if (type(trigger["number"]) is not int or trigger["number"] != number
                or base != repository.lower() or triggered != source):
            raise ValueError("mismatched pull request event")
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AdmissionError("INVALID_SOURCE", "pull request event does not bind the triggering source") from error

    current = fetch(repository, number, environ.get("GH_TOKEN"))
    try:
        if current["state"] not in ("open", "closed"):
            raise ValueError("unexpected pull request state")
        if (type(current["number"]) is not int or current["number"] != number
                or current["base"]["repo"]["full_name"].lower() != base):
            raise ValueError("wrong pull request API identity")
        if current["state"] == "closed":
            raise AdmissionError("CLOSED_PULL_REQUEST", "the source pull request is closed")
        live_number, live_base, live_head, live_ref, live_sha = pull_identity(current)
        if (live_number, live_base, live_head, live_ref) != (number, base, head, ref):
            raise ValueError("pull request repository or ref changed")
    except AdmissionError:
        raise
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise AdmissionError("API_UNAVAILABLE", "GitHub pull request identity could not be verified") from error
    if live_sha != source:
        raise AdmissionError("SUPERSEDED_SOURCE", f"current pull request head is {live_sha}")
    return {**result, "pull_request": number, "fork": head != base}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout_sha")
    args = parser.parse_args()
    try:
        result = admit(os.environ, args.checkout_sha)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write("sha=" + result["source"] + "\n")
    except AdmissionError as error:
        print(json.dumps({"disposition": error.disposition, "reason": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
