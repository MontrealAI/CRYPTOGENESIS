/* Exercise the native NIST API on disposable messages and fresh system RNG keys. */
#define _POSIX_C_SOURCE 200809L
#include "api.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { MESSAGE_BYTES = 384, SIGNED_BYTES = MESSAGE_BYTES + CRYPTO_BYTES };
static const unsigned char message[MESSAGE_BYTES] = "CRYPTOGENESIS/SOVEREIGN/sqisign-research/v1";

static unsigned long long now_ns(void) {
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        exit(2);
    return (unsigned long long)now.tv_sec * 1000000000ull + (unsigned long long)now.tv_nsec;
}

static int put_file(const char *path, const unsigned char *value, size_t size) {
    FILE *file = fopen(path, "wb");
    if (file == NULL)
        return 0;
    size_t written = fwrite(value, 1, size, file);
    int closed = fclose(file);
    return written == size && closed == 0;
}

static int get_file(const char *path, unsigned char *value, size_t size) {
    FILE *file = fopen(path, "rb");
    if (file == NULL)
        return 0;
    size_t read = fread(value, 1, size, file);
    int extra = fgetc(file);
    int read_error = ferror(file);
    int closed = fclose(file);
    return read == size && extra == EOF && read_error == 0 && closed == 0;
}

static int verify(const unsigned char *pk, const unsigned char *sm, size_t size) {
    unsigned char recovered[SIGNED_BYTES];
    unsigned long long recovered_size = 0;
    return crypto_sign_open(recovered, &recovered_size, sm, size, pk) == 0
        && recovered_size == sizeof(message) && memcmp(recovered, message, sizeof(message)) == 0;
}

static int rejects(const unsigned char *pk, const unsigned char *sm, size_t size) {
    unsigned char recovered[SIGNED_BYTES];
    unsigned long long recovered_size = 0;
    return crypto_sign_open(recovered, &recovered_size, sm, size, pk) != 0;
}

static int sample(unsigned long samples) {
    unsigned char pk[CRYPTO_PUBLICKEYBYTES], other_pk[CRYPTO_PUBLICKEYBYTES];
    unsigned char sk[CRYPTO_SECRETKEYBYTES], sm[SIGNED_BYTES];
    unsigned long long signed_size = 0;
    printf("%d %d %d\n", CRYPTO_PUBLICKEYBYTES, CRYPTO_BYTES, MESSAGE_BYTES);
    for (unsigned long index = 0; index < samples; index++) {
        unsigned long long before = now_ns();
        if (crypto_sign_keypair(pk, sk) != 0)
            return 3;
        unsigned long long after_key = now_ns();
        if (crypto_sign(sm, &signed_size, message, MESSAGE_BYTES, sk) != 0 || signed_size != SIGNED_BYTES)
            return 4;
        unsigned long long after_sign = now_ns();
        if (!verify(pk, sm, sizeof(sm)))
            return 5;
        unsigned long long after_verify = now_ns();
        printf("%llu %llu %llu\n", after_key - before, after_sign - after_key, after_verify - after_sign);
    }
    if (!put_file("sample.pk", pk, sizeof(pk)) || !put_file("sample.sm", sm, sizeof(sm)))
        return 6;
    if (crypto_sign_keypair(other_pk, sk) != 0 || !rejects(other_pk, sm, sizeof(sm)))
        return 7;
    sm[0] ^= 1;
    if (!rejects(pk, sm, sizeof(sm)))
        return 8;
    sm[0] ^= 1;
    sm[SIGNED_BYTES - 1] ^= 1;
    if (!rejects(pk, sm, sizeof(sm)))
        return 9;
    sm[SIGNED_BYTES - 1] ^= 1;
    if (!rejects(pk, sm, sizeof(sm) - 1))
        return 10;
    return 0;
}

int main(int argc, char *argv[]) {
    if (argc != 2)
        return 1;
    if (strcmp(argv[1], "cross-verify") == 0) {
        unsigned char pk[CRYPTO_PUBLICKEYBYTES], sm[SIGNED_BYTES];
        return !get_file("peer.pk", pk, sizeof(pk)) || !get_file("peer.sm", sm, sizeof(sm))
            || !verify(pk, sm, sizeof(sm));
    }
    char *end = 0;
    unsigned long samples = strtoul(argv[1], &end, 10);
    if (*end || samples < 1 || samples > 25)
        return 1;
    return sample(samples);
}
