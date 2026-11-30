/* CRYPTOGENESIS SOVEREIGN research harness. The KAT RNG is deliberately
 * deterministic. Only synthetic data enters or leaves this process. */
#include "api.h"
#include "rng.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { MESSAGE_SIZE = 384, SIGNED_SIZE = MESSAGE_SIZE + CRYPTO_BYTES };

static void message_bytes(unsigned char message[MESSAGE_SIZE]) {
    memset(message, 0, MESSAGE_SIZE);
    const char prefix[] = "CRYPTOGENESIS/SOVEREIGN/pq-evidence/v1";
    memcpy(message, prefix, sizeof(prefix) - 1);
}

static unsigned long long now_ns(void) {
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        exit(2);
    return (unsigned long long)now.tv_sec * 1000000000ull + (unsigned long long)now.tv_nsec;
}

static int output_file(const char *name, const void *data, size_t size) {
    FILE *file = fopen(name, "wb");
    if (file == NULL)
        return -1;
    size_t written = fwrite(data, 1, size, file);
    int closed = fclose(file);
    return (written == size && closed == 0) ? 0 : -1;
}

static int input_file(const char *name, void *data, size_t size) {
    FILE *file = fopen(name, "rb");
    if (file == NULL)
        return -1;
    size_t read = fread(data, 1, size, file);
    int extra = fgetc(file);
    int closed = fclose(file);
    return (read == size && extra == EOF && closed == 0) ? 0 : -1;
}

static int verify(const unsigned char public_key[CRYPTO_PUBLICKEYBYTES],
                  const unsigned char signed_message[SIGNED_SIZE]) {
    unsigned char recovered[SIGNED_SIZE];
    unsigned char expected[MESSAGE_SIZE];
    unsigned long long size = 0;
    message_bytes(expected);
    return crypto_sign_open(recovered, &size, signed_message, SIGNED_SIZE, public_key) == 0 &&
           size == MESSAGE_SIZE && memcmp(recovered, expected, MESSAGE_SIZE) == 0;
}

static int benchmark(unsigned int samples, unsigned char offset) {
    unsigned char public_key[CRYPTO_PUBLICKEYBYTES], other_key[CRYPTO_PUBLICKEYBYTES];
    unsigned char secret[CRYPTO_SECRETKEYBYTES], signed_message[SIGNED_SIZE], message[MESSAGE_SIZE];
    unsigned char seed[48] = {0};
    unsigned long long size = 0;

    seed[0] = offset;
    randombytes_init(seed, NULL, 256);
    message_bytes(message);
    printf("%d %d %d\n", CRYPTO_PUBLICKEYBYTES, CRYPTO_BYTES, MESSAGE_SIZE);
    for (unsigned int sample = 0; sample < samples; sample++) {
        unsigned long long begin = now_ns();
        if (crypto_sign_keypair(public_key, secret) != 0)
            return 2;
        unsigned long long generated = now_ns();
        if (crypto_sign(signed_message, &size, message, MESSAGE_SIZE, secret) != 0 ||
            size != SIGNED_SIZE)
            return 3;
        unsigned long long signed_at = now_ns();
        if (!verify(public_key, signed_message))
            return 4;
        unsigned long long verified = now_ns();
        printf("%llu %llu %llu\n", generated - begin, signed_at - generated, verified - signed_at);
        if (sample == 0 && (output_file("sample.pk", public_key, sizeof(public_key)) ||
                            output_file("sample.sm", signed_message, sizeof(signed_message))))
            return 5;
    }
    if (crypto_sign_keypair(other_key, secret) != 0 || verify(other_key, signed_message))
        return 6;
    signed_message[0] ^= 1;
    if (verify(public_key, signed_message))
        return 7;
    signed_message[0] ^= 1;
    signed_message[SIGNED_SIZE - 1] ^= 1;
    if (verify(public_key, signed_message))
        return 8;
    return 0;
}

int main(int argc, char *argv[]) {
    if (argc == 2 && strcmp(argv[1], "cross-verify") == 0) {
        unsigned char pk[CRYPTO_PUBLICKEYBYTES], sm[SIGNED_SIZE];
        return input_file("peer.pk", pk, sizeof(pk)) || input_file("peer.sm", sm, sizeof(sm)) ||
               !verify(pk, sm);
    }
    if (argc != 3)
        return 1;
    char *end;
    unsigned long samples = strtoul(argv[1], &end, 10);
    if (*end || samples < 1 || samples > 100)
        return 1;
    if (strcmp(argv[2], "reference") == 0)
        return benchmark((unsigned int)samples, 1);
    if (strcmp(argv[2], "optimized") == 0)
        return benchmark((unsigned int)samples, 2);
    return 1;
}
