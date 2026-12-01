/* Disposable FAEST v3 bridge to the exact NIST API encoding. */
#define _DEFAULT_SOURCE
#include "api.h"

#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/random.h>
#include <sys/stat.h>
#include <unistd.h>

enum { MAX_MESSAGE_BYTES = 1024 * 1024 };

int rand_bytes(uint8_t *destination, size_t length) {
    // The callers do not consistently inspect status. Stop the operation if
    // system entropy is unavailable, so they never proceed with partial bytes.
    while (length != 0) {
        ssize_t received = getrandom(destination, length, 0);
        if (received < 0 && errno == EINTR)
            continue;
        if (received <= 0)
            _exit(2);
        destination += received;
        length -= (size_t)received;
    }
    return 0;
}

static int read_file(const char *path, unsigned char *bytes, size_t limit, size_t *size) {
    FILE *file = fopen(path, "rb");
    if (file == NULL)
        return 0;
    *size = fread(bytes, 1, limit, file);
    int complete = fgetc(file) == EOF && !ferror(file);
    int closed = fclose(file);
    return complete && closed == 0;
}

static int read_exact(const char *path, unsigned char *bytes, size_t length) {
    size_t size;
    return read_file(path, bytes, length, &size) && size == length;
}

static int write_new(const char *path, const unsigned char *bytes, size_t length) {
    FILE *file = fopen(path, "wbx");
    if (file == NULL)
        return 0;
    size_t written = fwrite(bytes, 1, length, file);
    int closed = fclose(file);
    return written == length && closed == 0;
}

static int generate(void) {
    unsigned char pk[CRYPTO_PUBLICKEYBYTES], sk[CRYPTO_SECRETKEYBYTES];
    int ok = crypto_sign_keypair(pk, sk) == 0
        && write_new("key.pub", pk, sizeof(pk))
        && write_new("key.sec", sk, sizeof(sk));
    explicit_bzero(sk, sizeof(sk));
    return ok ? 0 : 2;
}

static int sign(const unsigned char *message, size_t size, unsigned char *signed_message) {
    unsigned char sk[CRYPTO_SECRETKEYBYTES];
    unsigned long long signed_size = 0;
    int ok = read_exact("key.sec", sk, sizeof(sk))
        && crypto_sign(signed_message, &signed_size, message, size, sk) == 0
        && signed_size == size + CRYPTO_BYTES
        && memcmp(signed_message, message, size) == 0
        && write_new("signature.bin", signed_message + size, CRYPTO_BYTES);
    explicit_bzero(sk, sizeof(sk));
    return ok ? 0 : 2;
}

static int verify(unsigned char *message, size_t size, unsigned char *signed_message) {
    unsigned char pk[CRYPTO_PUBLICKEYBYTES];
    unsigned long long recovered_size = 0;
    if (!read_exact("key.pub", pk, sizeof(pk))
        || !read_exact("signature.bin", signed_message + size, CRYPTO_BYTES))
        return 2;
    memcpy(signed_message, message, size);
    int valid = crypto_sign_open(message, &recovered_size, signed_message, size + CRYPTO_BYTES, pk) == 0
        && recovered_size == size && memcmp(message, signed_message, size) == 0;
    puts(valid ? "valid" : "invalid");
    return 0;
}

int main(int argc, char *argv[]) {
    if (argc != 2)
        return 2;
    umask(0077);
    if (strcmp(argv[1], "keygen") == 0)
        return generate();
    if (strcmp(argv[1], "sizes") == 0) {
        printf("%d %d %d\n", CRYPTO_PUBLICKEYBYTES, CRYPTO_SECRETKEYBYTES, CRYPTO_BYTES);
        return 0;
    }
    if (strcmp(argv[1], "sign") != 0 && strcmp(argv[1], "verify") != 0)
        return 2;
    unsigned char *message = malloc(MAX_MESSAGE_BYTES);
    unsigned char *signed_message = malloc(MAX_MESSAGE_BYTES + CRYPTO_BYTES);
    size_t size;
    int result = 2;
    if (message != NULL && signed_message != NULL
        && read_file("message.bin", message, MAX_MESSAGE_BYTES, &size) && size > 0)
        result = strcmp(argv[1], "sign") == 0 ? sign(message, size, signed_message)
                                             : verify(message, size, signed_message);
    free(message);
    free(signed_message);
    return result;
}
