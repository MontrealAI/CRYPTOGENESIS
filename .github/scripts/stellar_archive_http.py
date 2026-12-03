"""Small GitHub REST transport. Keep the privileged workflow's embedded copy byte-identical."""
import http.client
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit


# Only known nonsecret response metadata can appear in Actions logs.
def safe_header(headers, name, pattern):
    value = headers.get(name, "")
    return value if re.fullmatch(pattern, value) else ""


def response_info(status, headers):
    fields = (("x-github-request-id", r"[a-zA-Z0-9:-]{1,100}"), ("x-ratelimit-remaining", r"[0-9]{1,12}"),
              ("x-ratelimit-reset", r"[0-9]{1,16}"), ("retry-after", r"[0-9]{1,12}|[A-Z][a-z]{2}, [0-9]{2} [A-Z][a-z]{2} [0-9]{4} [0-9:]{8} GMT"))
    return "HTTP " + str(status) + "".join(" " + k + "=" + v for k, pattern in fields
                                           if (v := safe_header(headers, k, pattern)))


def delay_for(status, headers, message, attempt, now):
    delay = None
    retry = headers.get("Retry-After")
    if retry:
        if retry.isascii() and retry.isdigit():
            delay = int(retry)
        else:
            try:
                delay = max(0, int(parsedate_to_datetime(retry).timestamp() - now) + 1)
            except (ValueError, TypeError, OverflowError):
                pass
    remaining = headers.get("X-RateLimit-Remaining")
    reset = headers.get("X-RateLimit-Reset", "")
    if remaining == "0" and reset.isascii() and reset.isdigit():
        delay = max(delay or 0, int(reset) - int(now) + 1)
    limited = status == 429 or status == 403 and (retry is not None or remaining == "0"
              or b"rate limit" in message.lower() or b"abuse detection" in message.lower())
    if limited:
        # GitHub requests at least one minute for a secondary limit without a server delay.
        return max(1, delay) if delay is not None else 60 * (2 ** attempt)
    if status in (500, 502, 503, 504):
        return max(1, delay) if delay is not None else 2 ** (attempt + 1)
    return None


def download_media(endpoint):
    """Choose the GitHub endpoint's representation before following its temporary HTTPS location."""
    if re.fullmatch(r"actions/artifacts/[0-9]+/zip", endpoint):
        return "application/vnd.github+json"
    if re.fullmatch(r"releases/assets/[0-9]+", endpoint):
        return "application/octet-stream"
    if endpoint.startswith("contents/"):
        return "application/vnd.github.raw+json"
    raise ValueError("unrecognized GitHub archival download route")


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != "https" or req.get_method() != "GET":
            raise ValueError("refusing an unexpected GitHub redirect")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None:
            redirected.remove_header("Authorization")
            if urlsplit(req.full_url).hostname != urlsplit(newurl).hostname:
                redirected.remove_header("Accept")
                redirected.remove_header("X-github-api-version")
                redirected.add_header("Accept", "*/*")
        return redirected


def request_github(repo, endpoint, *, method="GET", payload=None, missing=False, stream=None,
                   accept="application/vnd.github+json"):
    url = "https://api.github.com/repos/" + repo + "/" + endpoint
    headers = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "STELLAR-evidence-archiver"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, method=method, data=json.dumps(payload).encode() if payload is not None else None,
                                 headers=headers)
    token = os.environ.get("GH_TOKEN")
    if token:
        req.add_unredirected_header("Authorization", "Bearer " + token)
    elif method != "GET":
        raise ValueError("authenticated GitHub write required")
    opener = urllib.request.build_opener(GitHubRedirect())
    waited = 0
    for attempt in range(4):
        if stream is not None:
            stream.seek(0)
            stream.truncate()
        try:
            with opener.open(req, timeout=180) as response:
                if stream is not None:
                    shutil.copyfileobj(response, stream, 1024 * 1024)
                    return None
                return json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                status, source_headers = error.code, error.headers
                body = error.read(16384)
                api_origin = urlsplit(error.geturl()).hostname == "api.github.com"
            if missing and method == "GET" and status == 404 and api_origin:
                return None
            info = response_info(status, source_headers)
            delay = delay_for(status, source_headers, body, attempt, time.time())
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as error:
            info = "transport=" + type(error).__name__
            delay = 2 ** (attempt + 1)
        # A write with an uncertain result is reconciled on a fresh run by inspecting its precise draft.
        if method != "GET" or delay is None or attempt == 3 or waited + delay > 3700:
            raise ValueError(f"GitHub {method} {endpoint} failed: {info}") from None
        print(f"GitHub GET {endpoint}: {info}, retry in {delay} seconds", flush=True)
        time.sleep(delay)
        waited += delay
