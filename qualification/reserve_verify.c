/* Public-input verifier for the pinned SQIsign and FAEST reference builds. */
#include "api.h"
#ifndef SQISIGN_BUILD_TYPE_REF
#include "faest_128f.h"
#endif

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { MAX_MESSAGE_BYTES = 1024 * 1024 };

static int read_file(const char *path, unsigned char *bytes, size_t limit, size_t *size) {
    FILE *file = fopen(path, "rb");
    if (file == NULL)
        return 0;
    *size = fread(bytes, 1, limit, file);
    int complete = fgetc(file) == EOF && !ferror(file);
    return fclose(file) == 0 && complete;
}

static int read_exact(const char *path, unsigned char *bytes, size_t length) {
    size_t size;
    return read_file(path, bytes, length, &size) && size == length;
}

static int verify(const unsigned char *key, const unsigned char *message, size_t size,
                  const unsigned char *signature) {
#ifdef SQISIGN_BUILD_TYPE_REF
    return crypto_sign_verify(signature, CRYPTO_BYTES, message, size, key) == 0;
#else
    return faest_128f_verify(key, message, size, signature, CRYPTO_BYTES) == 0;
#endif
}

int main(int argc, char *argv[]) {
    if (argc != 2)
        return 2;
    if (strcmp(argv[1], "sizes") == 0) {
        printf("%d %d\n", CRYPTO_PUBLICKEYBYTES, CRYPTO_BYTES);
        return 0;
    }
    if (strcmp(argv[1], "verify") != 0)
        return 2;
    unsigned char key[CRYPTO_PUBLICKEYBYTES], signature[CRYPTO_BYTES];
    unsigned char *message = malloc(MAX_MESSAGE_BYTES);
    size_t size;
    int result = 2;
    if (message != NULL && read_exact("key.pub", key, sizeof(key))
        && read_exact("signature.bin", signature, sizeof(signature))
        && read_file("message.bin", message, MAX_MESSAGE_BYTES, &size) && size > 0) {
        puts(verify(key, message, size, signature) ? "valid" : "invalid");
        result = 0;
    }
    free(message);
    return result;
}
