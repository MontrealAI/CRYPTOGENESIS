"""Trusted version selection for repository-attested software releases."""

from dataclasses import dataclass
from email.parser import BytesParser
from pathlib import Path
import re
from zipfile import ZipFile


REPOSITORY = "MontrealAI/CRYPTOGENESIS"
LEGACY_TAG = "sovereign-v1.0.0"
LEGACY_TITLE = "SOVEREIGN Ω v1.0.0 — GENESIS ∞"
SUCCESSOR_TITLE = "SOVEREIGN Ω vΩ.∞ — GENESIS TRANSCENDENCE ∞"
V333_TAG = "sovereign-v3.3.3"
V333_TITLE = "SOVEREIGN Ω v3.3.3 — GENESIS TRANSCENDENCE ∞"
_TAG = re.compile(r"sovereign-v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
_GIT = re.compile(r"[0-9a-f]{40}")


@dataclass(frozen=True)
class RepositoryReleaseIdentity:
    """Select the expected release before reading its bytes or publication metadata."""

    tag: str

    def __post_init__(self):
        match = _TAG.fullmatch(self.tag) if type(self.tag) is str else None
        if not match or tuple(map(int, match.groups())) < (1, 0, 0):
            raise ValueError("select a canonical numeric SOVEREIGN release tag at or after v1.0.0")

    @property
    def legacy(self):
        return self.tag == LEGACY_TAG

    @property
    def branch(self):
        return "release/" + self.tag

    @property
    def verification_branch(self):
        return "verification/" + self.tag

    @property
    def title(self):
        if self.tag == V333_TAG:
            return V333_TITLE
        return LEGACY_TITLE if self.legacy else SUCCESSOR_TITLE

    @property
    def package_version(self):
        return "0.1.0" if self.legacy else self.tag.removeprefix("sovereign-v")

    @property
    def dist_info(self):
        return f"cryptogenesis_omega-{self.package_version}.dist-info"

    @property
    def wheel(self):
        return f"cryptogenesis_omega-{self.package_version}-py3-none-any.whl"

    def document(self, source, tree):
        if not all(type(value) is str and _GIT.fullmatch(value) for value in (source, tree)):
            raise ValueError("exact production Git source and tree are required")
        return {"repository": REPOSITORY, "tag": self.tag, "source": source, "tree": tree}

    def manifest_identity(self, source, tree):
        fields = self.document(source, tree)
        if not self.legacy:
            # Keep the exact display title inside the bounded ASCII protocol.
            fields.update(title_utf8=self.title.encode("utf-8").hex(), package_version=self.package_version)
        return fields

    def verify_wheel(self, path):
        """Match the actual distribution and metadata to the selected numeric version."""
        path = Path(path)
        if path.name != self.wheel:
            raise ValueError("software wheel filename differs from the selected release version")
        name = self.dist_info + "/METADATA"
        with ZipFile(path) as archive:
            metadata = [entry for entry in archive.infolist() if entry.filename.endswith(".dist-info/METADATA")]
            if len(metadata) != 1 or metadata[0].filename != name or not 0 < metadata[0].file_size <= 1_048_576:
                raise ValueError("software wheel metadata differs from the selected release version")
            self.verify_metadata(archive.read(metadata[0]))

    def verify_metadata(self, raw):
        if not 0 < len(raw) <= 1_048_576:
            raise ValueError("invalid software wheel metadata size")
        data = BytesParser().parsebytes(raw, headersonly=True)
        if data.get_all("Name") != ["cryptogenesis-omega"] or data.get_all("Version") != [self.package_version]:
            raise ValueError("software wheel package identity differs from the selected release version")


LEGACY_IDENTITY = RepositoryReleaseIdentity(LEGACY_TAG)
