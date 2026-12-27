"""Windows TEST journey with bounded polling for a busy receipt reader.

The reviewed journey also supplies the STELLAR historical reader. Keep that
source and its transitive pins unchanged. Use its normal launcher, admission,
certificate, recovery and replay checks. No submission or writer is retried.
"""
import sqlite3
import sys
from time import monotonic, sleep

from qualification import wallet_journey


class JourneyNetwork(wallet_journey.JourneyNetwork):
    def wait_receipt(self, identity):
        deadline = monotonic() + 80
        last_busy = None
        while monotonic() < deadline:
            if self.error:
                raise self.error
            try:
                item = self.pool.receipt(identity)
            except sqlite3.OperationalError as error:
                # A concurrent commit may temporarily prevent even connection
                # setup. Poll only this read, never signing, intake or relay.
                code = getattr(error, "sqlite_errorcode", None)
                if type(code) is not int or (code & 0xff) != sqlite3.SQLITE_BUSY:
                    raise
                if last_busy is None:
                    print("Receipt read busy, retaining the original deadline", file=sys.stderr)
                last_busy = error
            else:
                if self.error:
                    raise self.error
                if item and item["state"] == "certified":
                    if item["id"] != identity:
                        raise ValueError("receipt identity mismatch")
                    if monotonic() >= deadline:
                        break
                    return item
                last_busy = None
            remaining = deadline - monotonic()
            if remaining > 0:
                sleep(min(.15, remaining))
        if self.error:
            raise self.error
        raise TimeoutError("native peers did not publish the exact transfer certificate") from last_busy

def main(argv=None):
    # Only the single-use qualification process selects this fixture.
    previous = wallet_journey.JourneyNetwork
    try:
        wallet_journey.JourneyNetwork = JourneyNetwork
        return wallet_journey.main(argv)
    finally:
        wallet_journey.JourneyNetwork = previous


if __name__ == "__main__":
    main()
