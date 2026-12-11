"""Compile the C99 header and feed binary Python requests to it byte by byte."""

import ctypes as c
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import codec, wallet_sdk
from qualification import one_device as one


WRAPPER = r"""
#include "one_receiver.h"

size_t receiver_size(void) { return sizeof(one_receiver); }

int receive_batch(const uint8_t *wire, size_t length, one_digest_fn digest, uint8_t *out)
{
    one_receiver r;
    size_t i;
    one_receiver_init(&r);
    for (i = 0; i < length; ++i) {
        if (one_receiver_feed(&r, wire[i]) == ONE_FAILED)
            break;
    }
    if (one_receiver_finish(&r, digest) != ONE_CHECKED)
        return -1;
    memcpy(out, r.request, r.size);
    return r.size;
}
"""
Digest = c.CFUNCTYPE(c.c_int, c.c_void_p, c.c_size_t, c.c_void_p)


@Digest
def hash_bytes(data, length, out):
    c.memmove(out, sha256(c.string_at(data, length)).digest(), 32)
    return 1


def wire(frames):
    stream = BytesIO()
    one.write_frames(stream, frames)
    return stream.getvalue()


def sample(size):
    """Canonical transport boundary vector, independent of the policy layer."""
    return one.transfer_frames("x" * (size - 2))


@unittest.skipUnless(shutil.which("cc"), "optional C99 compiler unavailable")
class OneReceiverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        lib = Path(temp.name) / "one.so"
        subprocess.run([shutil.which("cc"), "-std=c99", "-pedantic-errors", "-Wall", "-Wextra",
                        "-Werror", "-fPIC", "-shared", "-I", str(Path(one.__file__).parent),
                        "-x", "c", "-", "-o", str(lib)], input=WRAPPER, text=True, check=True)
        cls.module = c.CDLL(str(lib))
        cls.module.receiver_size.restype = c.c_size_t
        cls.module.receive_batch.argtypes = [c.c_char_p, c.c_size_t, Digest, c.c_void_p]
        cls.module.receive_batch.restype = c.c_int

    def receive(self, blob, callback=hash_bytes):
        output = c.create_string_buffer(one.LIMITS[one.REQUEST])
        n = self.module.receive_batch(blob, len(blob), callback, output)
        return None if n < 0 else output.raw[:n]

    def test_real_test_transfer_and_receiver_storage(self):
        chain, _, _ = one._fixture()
        request = wallet_sdk.prepare(chain, "transfer", "alice", {"to": "bob", "amount": 25})["request"]
        frames = one.transfer_frames(request)
        self.assertEqual(self.receive(wire(frames)), codec.canonical(request))
        self.assertLessEqual(self.module.receiver_size(), 9300)

    def test_boundary_lengths_reorder_and_identical_retries(self):
        for size in [2, one.CHUNK - 1, one.CHUNK, one.CHUNK + 1, 8191, 8192]:
            with self.subTest(size=size):
                frames = sample(size)
                expected = codec.canonical(one._receive(frames, one.REQUEST)[0])
                self.assertEqual(self.receive(wire(frames[::-1] * 2)), expected)
                self.assertIsNone(self.receive(wire(frames * 2 + frames[:1])))

    def test_truncation_bad_prefix_missing_frame_and_trailing_data(self):
        frames = sample(8192)
        batch = wire(frames)
        for broken in [b"", b"\0\0", b"\xff\xff", b"\0M", batch[:1], batch[:-1], batch[:-2],
                       batch[:-3], batch + b"\0", wire(frames[:-1]), wire(frames[1:])]:
            self.assertIsNone(self.receive(broken))

    def test_inconsistent_header_stream_hash_and_retry(self):
        frames = sample(8192)
        for i in [0, 4, 5, 7, 9, 11, 13, 45, 77, 1023]:
            head = bytearray(frames[0])
            head[i] ^= 1
            with self.subTest(offset=i):
                self.assertIsNone(self.receive(wire([bytes(head), *frames[1:]])))
                self.assertIsNone(self.receive(wire([frames[0], bytes(head), *frames[1:]])))
        other = one.transfer_frames("y" * 8190)
        self.assertIsNone(self.receive(wire([frames[0], *other[1:]])))
        self.assertIsNone(self.receive(wire([frames[0][:-1], *frames[1:]])))
        self.assertIsNone(self.receive(wire(frames), Digest()))
        self.assertIsNone(self.receive(wire(frames), Digest(lambda *_: 0)))


if __name__ == "__main__":
    unittest.main()
