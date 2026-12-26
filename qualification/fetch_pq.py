"""Fetch the hash-pinned NIST submissions or their exact publisher mirrors."""

from hashlib import file_digest
from html.parser import HTMLParser
from http.client import IncompleteRead
from pathlib import Path
import re
import stat
import sys
import tempfile
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from cryptogenesis.sovereign_pq import MAX_ARCHIVE_BYTES, load_lock

TIMEOUT_SECONDS = 60
MAX_DOWNLOAD_FORM_BYTES = 16 * 1024
DRIVE_DOWNLOAD = "https://drive.usercontent.google.com/download"


class PublicDownloadForm(HTMLParser):
    """Read the public Google Drive large-file form without credentials."""

    def __init__(self):
        super().__init__()
        self.in_form = False
        self.fields = {}
        self.form_count = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "form":
            self.in_form = (attributes.get("id") == "download-form"
                            and attributes.get("action") == DRIVE_DOWNLOAD
                            and attributes.get("method", "").lower() == "get")
            if self.in_form:
                self.form_count += 1
        elif self.in_form and tag == "input" and attributes.get("type") == "hidden":
            name, value = attributes.get("name"), attributes.get("value")
            if name in self.fields:
                raise ValueError("duplicate public download-form field")
            self.fields[name] = value

    def handle_endtag(self, tag):
        if tag == "form":
            self.in_form = False


def _confirmed_download(response, file_id):
    if urlsplit(response.geturl()).hostname != "drive.usercontent.google.com":
        raise ValueError("unexpected Drive confirmation origin")
    document = response.read(MAX_DOWNLOAD_FORM_BYTES + 1)
    if len(document) > MAX_DOWNLOAD_FORM_BYTES:
        raise ValueError("public download form exceeds its byte limit")
    parser = PublicDownloadForm()
    parser.feed(document.decode("utf-8"))
    fields = parser.fields
    if (parser.form_count != 1 or set(fields) != {"id", "export", "confirm", "uuid"}
            or fields["id"] != file_id or fields["export"] != "download" or fields["confirm"] != "t"
            or type(fields["uuid"]) is not str
            or re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", fields["uuid"]) is None):
        raise ValueError("Drive did not return the expected public large-file download form")
    return f"{DRIVE_DOWNLOAD}?{urlencode(fields)}"


def _copy_download(response, output, deadline):
    if urlsplit(response.geturl()).scheme != "https":
        raise ValueError("submission downloads must use HTTPS")
    with output.open("xb") as destination:
        while chunk := response.read(2**18):
            if monotonic() > deadline:
                raise TimeoutError("submission download exceeded its time limit")
            if destination.tell() + len(chunk) > MAX_ARCHIVE_BYTES:
                raise ValueError("source archive exceeds the size limit")
            destination.write(chunk)


def _download(source, output, deadline=None):
    # Direct callers (SQIsign) get one budget. Retrying callers pass their shared deadline.
    if deadline is None:
        deadline = monotonic() + TIMEOUT_SECONDS
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("submission download exceeded its time limit")
    with urlopen(source["url"], timeout=remaining) as response:
        drive_file_id = source.get("drive_file_id")
        if drive_file_id is None or response.headers.get_content_type() != "text/html":
            _copy_download(response, output, deadline)
            return
        confirmed = _confirmed_download(response, drive_file_id)
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError("submission download exceeded its time limit")
    with urlopen(confirmed, timeout=remaining) as response:
        _copy_download(response, output, deadline)


def _check_digest(path, candidate):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_ARCHIVE_BYTES:
        raise ValueError(f"expected a bounded, regular submission archive for {candidate['id']}")
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != candidate["sha256"]:
            raise ValueError(f"source digest mismatch for {candidate['id']}")


def _retry_delay(error, backoff):
    if isinstance(error, HTTPError):
        error.close()
        if error.code not in (408, 429, 500, 502, 503, 504):
            return None
        retry = (error.headers or {}).get("Retry-After")
        if retry is not None:
            # Skip a date, invalid header or an interval outside our budget.
            if re.fullmatch(r"[0-9]{1,2}", retry.strip()) is None:
                return None
            return max(backoff, int(retry))
        return backoff
    reason = error.reason if isinstance(error, URLError) else error
    return backoff if isinstance(reason, (TimeoutError, ConnectionResetError, IncompleteRead)) else None


def _fetch_source(source, temporary, candidate):
    # Share the original per-source time budget across transient retries.
    deadline = monotonic() + TIMEOUT_SECONDS
    for backoff in (1, 2, 4):
        try:
            _download(source, temporary, deadline)
        except (OSError, IncompleteRead) as exc:
            temporary.unlink(missing_ok=True)
            delay = _retry_delay(exc, backoff)
            if backoff == 4 or delay is None or monotonic() + delay >= deadline:
                raise
            sleep(delay)
        else:
            _check_digest(temporary, candidate)
            return


def _fetch_one(directory, candidate):
    path = directory / candidate["archive"]
    if path.exists() or path.is_symlink():
        _check_digest(path, candidate)
        return path
    errors = []
    sources = ({"url": candidate["url"]}, candidate["publisher_mirror"])
    with tempfile.TemporaryDirectory(dir=directory) as folder:
        temporary = Path(folder) / "download"
        for source in sources:
            try:
                _fetch_source(source, temporary, candidate)
            except (OSError, IncompleteRead, ValueError) as exc:
                errors.append(f"{urlsplit(source['url']).hostname}: {exc}")
                temporary.unlink(missing_ok=True)
                continue
            temporary.replace(path)
            return path
    raise ValueError(f"could not fetch exact {path.name} bytes ({'; '.join(errors)})")


def fetch(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for candidate in load_lock():
        print(_fetch_one(directory, candidate))


if __name__ == "__main__":
    try:
        fetch(Path(sys.argv[1]))
    except (IndexError, OSError, ValueError) as exc:
        sys.exit(f"PQ source acquisition: {exc}")
