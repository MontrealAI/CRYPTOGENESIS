#ifndef SOVEREIGN_ONE_RECEIVER_H
#define SOVEREIGN_ONE_RECEIVER_H

/*
 * ONE1 TEST request transport, C99. No heap, packed structs or native-endian loads.
 * Initialize one receiver per batch. Feed bytes until the zero length terminator.
 * Transport owns the deadline. On interruption discard the batch and reinitialize.
 * Only after one_receiver_finish succeeds may a separate policy engine read
 * request[0..size) and validate canonical encoding, TEST scope and user intent.
 * A transport digest checks integrity only. This code cannot authorize or sign.
 */
#include <stddef.h>
#include <stdint.h>
#include <string.h>

enum {
    ONE_FRAME_BYTES = 1024, ONE_HEADER_BYTES = 77,
    ONE_CHUNK_BYTES = ONE_FRAME_BYTES - ONE_HEADER_BYTES,
    ONE_REQUEST_BYTES = 8192,
    ONE_MAX_CHUNKS = (ONE_REQUEST_BYTES + ONE_CHUNK_BYTES - 1) / ONE_CHUNK_BYTES,
    ONE_FAILED = -1, ONE_MORE = 0, ONE_END = 1, ONE_CHECKED = 2
};

/* Return exactly 1 after writing the full 32-byte SHA-256 digest. */
typedef int (*one_digest_fn)(const uint8_t *, size_t, uint8_t *);

typedef struct {
    uint8_t request[ONE_REQUEST_BYTES], frame[ONE_FRAME_BYTES], pin[32];
    uint16_t size, count, seen, received, length, used;
    int8_t status;
} one_receiver;

static inline void one_receiver_init(one_receiver *r)
{
    memset(r, 0, sizeof *r);
}

static inline uint16_t one_read16(const uint8_t *p)
{
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

/* Called with one complete bounded frame. The wire header is !4sBHHI32s32s. */
static inline int one_receiver_frame(one_receiver *r)
{
    const uint8_t *p = r->frame;
    uint16_t index = one_read16(p + 5), count = one_read16(p + 7);
    uint32_t size = ((uint32_t)one_read16(p + 9) << 16) | one_read16(p + 11);
    size_t offset, n;
    uint16_t bit;
    if (memcmp(p, "ONE1", 4) || p[4] != 1 || size == 0 || size > ONE_REQUEST_BYTES ||
        count != (size + ONE_CHUNK_BYTES - 1) / ONE_CHUNK_BYTES || index >= count ||
        r->received >= 2u * count || memcmp(p + 13, p + 45, 32))
        return 0;
    if (r->received == 0) {
        r->size = (uint16_t)size;
        r->count = count;
        memcpy(r->pin, p + 13, 32);
    } else if (r->size != size || r->count != count || memcmp(r->pin, p + 13, 32)) {
        return 0;
    }
    offset = index * ONE_CHUNK_BYTES;
    n = size - offset;
    if (n > ONE_CHUNK_BYTES)
        n = ONE_CHUNK_BYTES;
    if (r->length != ONE_HEADER_BYTES + n)
        return 0;
    bit = (uint16_t)(1u << index);
    if ((r->seen & bit) && memcmp(r->request + offset, p + ONE_HEADER_BYTES, n))
        return 0;
    memcpy(r->request + offset, p + ONE_HEADER_BYTES, n);
    r->seen |= bit;
    r->received++;
    return 1;
}

/* ONE_END identifies the delimiter. Only finish can transition to ONE_CHECKED. */
static inline int one_receiver_feed(one_receiver *r, uint8_t byte)
{
    if (r->status != ONE_MORE)
        return r->status = ONE_FAILED;
    if (r->used == 0) {
        r->length = (uint16_t)((uint16_t)byte << 8);
        r->used = 1;
    } else if (r->used == 1) {
        r->length |= byte;
        if (!r->length) {
            if (!r->count || r->seen != ((1u << r->count) - 1u))
                return r->status = ONE_FAILED;
            return r->status = ONE_END;
        }
        if (r->length <= ONE_HEADER_BYTES || r->length > ONE_FRAME_BYTES)
            return r->status = ONE_FAILED;
        r->used = 2;
    } else {
        r->frame[r->used - 2] = byte;
        if (++r->used == r->length + 2) {
            if (!one_receiver_frame(r))
                return r->status = ONE_FAILED;
            r->used = 0;
        }
    }
    return ONE_MORE;
}

static inline int one_receiver_finish(one_receiver *r, one_digest_fn sha256)
{
    uint8_t actual[32];
    if (r->status != ONE_END || !sha256 || sha256(r->request, r->size, actual) != 1 ||
        memcmp(r->pin, actual, 32))
        return r->status = ONE_FAILED;
    return r->status = ONE_CHECKED;
}
#endif
