"""OpenSSL default-provider operations with no private-key filesystem I/O."""

from contextlib import contextmanager
import ctypes as C
from pathlib import Path

from .crypto import CryptoError


PROP = b"provider=default"
NO_LOAD_CONFIG = 0x00000080
PTR = C.c_void_p
SIZE_PTR = C.POINTER(C.c_size_t)
PEM_PASSWORD = C.CFUNCTYPE(C.c_int, PTR, C.c_int, C.c_int, PTR)
REFUSE_PASSWORD = PEM_PASSWORD(lambda *_: -1)


def _checked(value):
    if value != 1:
        raise CryptoError("OpenSSL default-provider operation failed")


class MemoryCrypto:
    def __init__(self, path):
        library = Path(path)
        if not library.is_absolute() or not library.is_file():
            raise CryptoError("select an absolute local libcrypto file")
        try:
            self.lib = C.CDLL(str(library))
            self._bind()
            # The application only enrolls the built-in default provider.
            _checked(self.lib.OPENSSL_init_crypto(NO_LOAD_CONFIG, None))
            self.version = self.lib.OpenSSL_version(0).decode("ascii")
            if self.lib.OpenSSL_version_num() < 0x30500000:
                raise CryptoError("OpenSSL 3.5 or newer is required")
        except (OSError, AttributeError, UnicodeError) as error:
            raise CryptoError("could not load the required libcrypto interface") from error

    def _bind(self):
        for name, result, args in (
            ("OPENSSL_init_crypto", C.c_int, (C.c_uint64, PTR)),
            ("OpenSSL_version", C.c_char_p, (C.c_int,)),
            ("OpenSSL_version_num", C.c_ulong, ()),
            ("BIO_new_mem_buf", PTR, (PTR, C.c_int)),
            ("BIO_new", PTR, (PTR,)),
            ("BIO_s_mem", PTR, ()),
            ("BIO_s_secmem", PTR, ()),
            ("BIO_read", C.c_int, (PTR, PTR, C.c_int)),
            ("BIO_ctrl_pending", C.c_size_t, (PTR,)),
            ("BIO_free", C.c_int, (PTR,)),
            ("PEM_read_bio_PrivateKey_ex", PTR, (PTR, PTR, PEM_PASSWORD, PTR, PTR, C.c_char_p)),
            ("PEM_write_bio_PrivateKey", C.c_int, (PTR, PTR, PTR, PTR, C.c_int, PTR, PTR)),
            ("d2i_PUBKEY_bio", PTR, (PTR, PTR)),
            ("i2d_PUBKEY_bio", C.c_int, (PTR, PTR)),
            ("EVP_PKEY_free", None, (PTR,)),
            ("EVP_PKEY_CTX_new_from_pkey", PTR, (PTR, PTR, C.c_char_p)),
            ("EVP_PKEY_CTX_new_from_name", PTR, (PTR, C.c_char_p, C.c_char_p)),
            ("EVP_PKEY_CTX_free", None, (PTR,)),
            ("EVP_PKEY_CTX_ctrl_str", C.c_int, (PTR, C.c_char_p, C.c_char_p)),
            ("EVP_PKEY_keygen_init", C.c_int, (PTR,)),
            ("EVP_PKEY_generate", C.c_int, (PTR, C.POINTER(PTR))),
            ("EVP_PKEY_public_check", C.c_int, (PTR,)),
            ("EVP_MD_CTX_new", PTR, ()),
            ("EVP_MD_CTX_free", None, (PTR,)),
            ("EVP_DigestSignInit_ex", C.c_int, (PTR, C.POINTER(PTR), C.c_char_p, PTR, C.c_char_p, PTR, PTR)),
            ("EVP_DigestSign", C.c_int, (PTR, PTR, SIZE_PTR, C.c_char_p, C.c_size_t)),
            ("EVP_DigestVerifyInit_ex", C.c_int, (PTR, C.POINTER(PTR), C.c_char_p, PTR, C.c_char_p, PTR, PTR)),
            ("EVP_DigestVerify", C.c_int, (PTR, C.c_char_p, C.c_size_t, C.c_char_p, C.c_size_t)),
            ("ERR_clear_error", None, ()),
        ):
            call = getattr(self.lib, name)
            call.restype = result
            call.argtypes = args

    @contextmanager
    def _owned(self, handle, release):
        if not handle:
            raise CryptoError("OpenSSL could not decode or allocate cryptographic material")
        try:
            yield handle
        finally:
            release(handle)
            self.lib.ERR_clear_error()

    @contextmanager
    def _key(self, material, *, public):
        buffer = C.create_string_buffer(material)
        try:
            with self._owned(self.lib.BIO_new_mem_buf(buffer, len(material)), self.lib.BIO_free) as bio:
                if public:
                    key = self.lib.d2i_PUBKEY_bio(bio, None)
                else:
                    key = self.lib.PEM_read_bio_PrivateKey_ex(bio, None, REFUSE_PASSWORD, None, None, PROP)
                with self._owned(key, self.lib.EVP_PKEY_free):
                    yield key
        finally:
            C.memset(buffer, 0, len(buffer))

    def _encode(self, key, *, public):
        lib = self.lib
        kind = lib.BIO_s_mem() if public else lib.BIO_s_secmem()
        with self._owned(lib.BIO_new(kind), lib.BIO_free) as bio:
            if public:
                _checked(lib.i2d_PUBKEY_bio(bio, key))
            else:
                _checked(lib.PEM_write_bio_PrivateKey(bio, key, None, None, 0, None, None))
            size = lib.BIO_ctrl_pending(bio)
            if not 0 < size <= 32768:
                raise CryptoError("OpenSSL returned an invalid key length")
            buffer = C.create_string_buffer(size)
            try:
                if lib.BIO_read(bio, buffer, size) != size:
                    raise CryptoError("OpenSSL returned an incomplete key")
                return buffer.raw
            finally:
                C.memset(buffer, 0, size)

    def _controls(self, context, options):
        for name, value in options:
            _checked(self.lib.EVP_PKEY_CTX_ctrl_str(context, name.encode("ascii"), value.encode("ascii")))

    def generate(self, algorithm, options):
        lib = self.lib
        with self._owned(lib.EVP_PKEY_CTX_new_from_name(None, algorithm.encode("ascii"), PROP),
                         lib.EVP_PKEY_CTX_free) as context:
            _checked(lib.EVP_PKEY_keygen_init(context))
            self._controls(context, options)
            key = PTR()
            _checked(lib.EVP_PKEY_generate(context, C.byref(key)))
            with self._owned(key, lib.EVP_PKEY_free):
                return self._encode(key, public=False)

    def public_bytes(self, private):
        with self._key(private, public=False) as key:
            return self._encode(key, public=True)

    def check_public(self, public):
        lib = self.lib
        with self._key(public, public=True) as key, self._owned(
                lib.EVP_PKEY_CTX_new_from_pkey(None, key, PROP), lib.EVP_PKEY_CTX_free) as context:
            _checked(lib.EVP_PKEY_public_check(context))

    def signature(self, material, message, *, length, options, digest, signature=None):
        lib = self.lib
        verify = signature is not None
        with self._key(material, public=verify) as key, self._owned(lib.EVP_MD_CTX_new(), lib.EVP_MD_CTX_free) as context:
            controls = PTR()
            initialize = lib.EVP_DigestVerifyInit_ex if verify else lib.EVP_DigestSignInit_ex
            _checked(initialize(context, C.byref(controls), digest, None, PROP, key, None))
            self._controls(controls, options)
            if verify:
                return lib.EVP_DigestVerify(context, signature, len(signature), message, len(message)) == 1
            output = C.create_string_buffer(length)
            actual = C.c_size_t(length)
            _checked(lib.EVP_DigestSign(context, output, C.byref(actual), message, len(message)))
            if actual.value != length:
                raise CryptoError("OpenSSL returned an invalid signature length")
            return output.raw
