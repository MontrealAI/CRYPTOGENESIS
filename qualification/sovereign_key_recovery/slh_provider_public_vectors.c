/* Public-vector qualification of an SLH-DSA raw private key import. */
#include <openssl/core_names.h>
#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <openssl/params.h>
#include <stdint.h>
#include <string.h>

#include "slh_dsa.h"

int sovereign_slh_public_vector(const uint8_t *seed, size_t seed_length,
                                uint8_t *public_key, size_t public_length);

int sovereign_slh_public_vector(const uint8_t *seed, size_t seed_length,
                                uint8_t *public_key, size_t public_length)
{
    enum { PART_LENGTH = 16, PUBLIC_LENGTH = 32, PRIVATE_LENGTH = 64, SIGNATURE_LENGTH = 17088 };
    static const unsigned char message[] = "SOVEREIGN public key import qualification";
    static const unsigned char different[] = "SOVEREIGN different public vector message";
    const char *algorithm = "SLH-DSA-SHA2-128f";
    unsigned char private_bytes[PRIVATE_LENGTH] = {0};
    unsigned char public_bytes[PUBLIC_LENGTH] = {0};
    unsigned char readback[PUBLIC_LENGTH];
    unsigned char signature[SIGNATURE_LENGTH];
    size_t readback_length = 0, signature_length = sizeof(signature);
    EVP_PKEY_CTX *importer = NULL, *reader = NULL;
    EVP_PKEY *signing_key = NULL, *verify_key = NULL;
    EVP_MD_CTX *signer = NULL, *verifier = NULL;
    int result = 0;

    if (!seed || !public_key || seed_length != 3 * PART_LENGTH || public_length != PUBLIC_LENGTH)
        return 0;
    if (slh_keygen_internal(private_bytes, public_bytes, seed, seed + PART_LENGTH,
                           seed + 2 * PART_LENGTH, &slh_dsa_sha2_128f) != 0)
        goto done;

    OSSL_PARAM key_params[] = {
        OSSL_PARAM_construct_octet_string(OSSL_PKEY_PARAM_PRIV_KEY, private_bytes, sizeof(private_bytes)),
        OSSL_PARAM_construct_octet_string(OSSL_PKEY_PARAM_PUB_KEY, public_bytes, sizeof(public_bytes)),
        OSSL_PARAM_construct_end()
    };
    OSSL_PARAM public_params[] = {
        OSSL_PARAM_construct_octet_string(OSSL_PKEY_PARAM_PUB_KEY, public_bytes, sizeof(public_bytes)),
        OSSL_PARAM_construct_end()
    };

    importer = EVP_PKEY_CTX_new_from_name(NULL, algorithm, "provider=default");
    reader = EVP_PKEY_CTX_new_from_name(NULL, algorithm, "provider=default");
    signer = EVP_MD_CTX_new();
    verifier = EVP_MD_CTX_new();
    if (!importer || !reader || !signer || !verifier ||
        EVP_PKEY_fromdata_init(importer) != 1 ||
        EVP_PKEY_fromdata(importer, &signing_key, EVP_PKEY_KEYPAIR, key_params) != 1 ||
        EVP_PKEY_fromdata_init(reader) != 1 ||
        EVP_PKEY_fromdata(reader, &verify_key, EVP_PKEY_PUBLIC_KEY, public_params) != 1 ||
        EVP_PKEY_get_octet_string_param(signing_key, OSSL_PKEY_PARAM_PUB_KEY, readback,
                                       sizeof(readback), &readback_length) != 1 ||
        readback_length != sizeof(public_bytes) || CRYPTO_memcmp(readback, public_bytes, sizeof(readback)) != 0 ||
        EVP_DigestSignInit_ex(signer, NULL, NULL, NULL, "provider=default", signing_key, NULL) != 1 ||
        EVP_DigestSign(signer, signature, &signature_length, message, sizeof(message) - 1) != 1 ||
        signature_length != SIGNATURE_LENGTH ||
        EVP_DigestVerifyInit_ex(verifier, NULL, NULL, NULL, "provider=default", verify_key, NULL) != 1 ||
        EVP_DigestVerify(verifier, signature, signature_length, message, sizeof(message) - 1) != 1)
        goto done;

    if (EVP_MD_CTX_reset(verifier) != 1 ||
        EVP_DigestVerifyInit_ex(verifier, NULL, NULL, NULL, "provider=default", verify_key, NULL) != 1 ||
        EVP_DigestVerify(verifier, signature, signature_length, different, sizeof(different) - 1) != 0)
        goto done;
    memcpy(public_key, public_bytes, sizeof(public_bytes));
    result = 1;

done:
    EVP_MD_CTX_free(verifier);
    EVP_MD_CTX_free(signer);
    EVP_PKEY_free(verify_key);
    EVP_PKEY_free(signing_key);
    EVP_PKEY_CTX_free(reader);
    EVP_PKEY_CTX_free(importer);
    OPENSSL_cleanse(private_bytes, sizeof(private_bytes));
    return result;
}
