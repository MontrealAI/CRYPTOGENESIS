"""Research-only verification observation. Does not change native bool authority.

REFUSED is intentionally NOT a cryptographic-invalidity proof. Only locally
observed explicit I/O interruption or terminated subprocess is retryable.
No exception message, backend stderr, packet data or secret is exposed.
"""
from contextvars import ContextVar
from dataclasses import dataclass
from enum import Enum
import subprocess

from cryptogenesis.crypto import CryptoError, OpenSSLCrypto

class Outcome(str, Enum):
    VALID = "valid"
    REFUSED = "refused_unclassified"
    INTERRUPTED = "explicit_local_interruption"

@dataclass(frozen=True)
class Verification:
    outcome: Outcome
    @property
    def authorized(self):
        return self.outcome is Outcome.VALID

def _explicit(error):
    return isinstance(error,(OSError,subprocess.TimeoutExpired)) or (
        isinstance(error,CryptoError) and
        isinstance(error.__cause__,(OSError,subprocess.TimeoutExpired))
    )

class ObservedCrypto(OpenSSLCrypto):
    """Preserve original implementation; add an instance-local observation scope."""
    def __init__(self,*args,**kwargs):
        self._observation=ContextVar("verification_observation", default=None)
        super().__init__(*args,**kwargs)

    def _interrupted(self):
        marker=self._observation.get()
        if marker is not None:
            marker[0]=True

    def _run(self,*args,**kwargs):
        try:
            result=super()._run(*args,**kwargs)
        except (CryptoError,OSError,subprocess.TimeoutExpired) as error:
            if _explicit(error):
                self._interrupted()
            raise
        if result.returncode < 0:
            self._interrupted()
        return result

    def _validated_public_bytes(self,*args,**kwargs):
        try:
            return super()._validated_public_bytes(*args,**kwargs)
        except (CryptoError,OSError) as error:
            if _explicit(error):
                self._interrupted()
            raise

    def _memory_signature(self,*args,**kwargs):
        try:
            return super()._memory_signature(*args,**kwargs)
        except (CryptoError,OSError) as error:
            if _explicit(error):
                self._interrupted()
            raise

    def verify_detailed(self,*args):
        marker=[False]
        key=self._observation.set(marker)
        try:
            valid=super().verify(*args)
            return Verification(Outcome.VALID if valid else
                Outcome.INTERRUPTED if marker[0] else Outcome.REFUSED)
        finally:
            self._observation.reset(key)
