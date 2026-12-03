#include <stdint.h>

#define HOST(NAME) __attribute__((import_module("sovereign"), import_name(NAME)))
HOST("read") int64_t read_word(int64_t key);
HOST("write") void write_word(int64_t key, int64_t value);
HOST("owner") int64_t owner(void);
HOST("emit") void emit(int64_t kind, int64_t first, int64_t second);

#define MAX_STATE ((INT64_C(1) << 38) - 5)
#define MAX_POSITION (INT64_C(1) << 58)
#define TAPE_BASE (INT64_C(1) << 40)
enum { STATE, POSITION, STEPS, STARTED, PAGES, RULE_BASE = 16, CELLS = 31 };

static int valid_position(int64_t at) {
    return at >= -MAX_POSITION && at <= MAX_POSITION;
}

static uint64_t coordinate(int64_t at) {
    return at >= 0 ? (uint64_t)at * 2 : (uint64_t)(-at) * 2 - 1;
}

static int64_t cell(int64_t at) {
    uint64_t index = coordinate(at);
    uint64_t word = (uint64_t)read_word(TAPE_BASE + (int64_t)(index / CELLS));
    return (int64_t)((word >> ((index % CELLS) * 2)) & 3);
}

static void write_cell(int64_t at, int64_t symbol) {
    uint64_t index = coordinate(at);
    uint64_t shift = (index % CELLS) * 2;
    int64_t key = TAPE_BASE + (int64_t)(index / CELLS);
    uint64_t before = (uint64_t)read_word(key);
    uint64_t after = (before & ~(UINT64_C(3) << shift)) | ((uint64_t)symbol << shift);
    if (!before && after) write_word(PAGES, read_word(PAGES) + 1);
    if (before && !after) write_word(PAGES, read_word(PAGES) - 1);
    write_word(key, (int64_t)after);
}

static int64_t advance(int64_t budget) {
    int64_t state = read_word(STATE);
    int64_t position = read_word(POSITION);
    int64_t steps = read_word(STEPS);
    int64_t completed = 0;
    while (completed < budget && state) {
        int64_t instruction = read_word(RULE_BASE + 4 * state + cell(position));
        if (!instruction) {
            state = 0;
            break;
        }
        instruction -= 1;
        int64_t next = position + ((instruction & 1) ? 1 : -1);
        if (steps == INT64_MAX || !valid_position(next)) return -1;
        write_cell(position, (instruction >> 1) & 3);
        position = next;
        state = instruction >> 3;
        steps += 1;
        completed += 1;
    }
    write_word(STATE, state);
    write_word(POSITION, position);
    write_word(STEPS, steps);
    emit(1, steps, state);
    return completed;
}

int64_t execute(int64_t caller, int64_t op, int64_t a, int64_t b, int64_t c) {
    if (caller != owner()) return -1;
    if (op == 4) {
        if (a < 1 || a > 256 || b || c || !read_word(STARTED)) return -1;
        return advance(a);
    }
    if (read_word(STARTED)) return -1;
    if (op == 1 && a > 0 && a <= MAX_STATE && b >= 0 && b <= 3 && c > 0 && ((c - 1) >> 3) <= MAX_STATE) {
        write_word(RULE_BASE + 4 * a + b, c);
    } else if (op == 2 && valid_position(a) && b >= 0 && b <= 3 && !c) {
        write_cell(a, b);
    } else if (op == 3 && a > 0 && a <= MAX_STATE && valid_position(b) && !c) {
        write_word(STATE, a);
        write_word(POSITION, b);
        write_word(STARTED, 1);
    } else {
        return -1;
    }
    return 0;
}

int64_t query(int64_t caller, int64_t op, int64_t at, int64_t b, int64_t c) {
    (void)caller;
    if (b || c) return -1;
    switch (op) {
        case 0: return read_word(STATE);
        case 1: return read_word(POSITION);
        case 2: return read_word(STEPS);
        case 3: return valid_position(at) ? cell(at) : -1;
        case 4: return read_word(PAGES);
        default: return -1;
    }
}
