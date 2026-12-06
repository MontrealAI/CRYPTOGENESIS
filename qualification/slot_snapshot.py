"""Pack a valueless EVM slot checkpoint while preserving its native root."""

from bisect import bisect_left
from operator import itemgetter

from cryptogenesis.evm_storage_tree import LEAF_KIND, SlotTree, _branch, _leaf


WORD_BYTES = 32
ENTRY_BYTES = 2 * WORD_BYTES


def write(tree, stream):
    """Write nonzero slots in canonical order as fixed-width key/value records."""
    for _, node in tree.objects():
        if node["kind"] == LEAF_KIND:
            stream.write(bytes.fromhex(node["slot"] + node["value"]))


def restore(stream, *, root, words, maximum_words):
    """Restore a packed checkpoint authenticated by an independently held root and count."""
    if type(words) is not int or type(maximum_words) is not int or not 0 <= words <= maximum_words:
        raise ValueError("slot checkpoint exceeds the supplied word budget")

    entries = []
    previous = -1
    for _ in range(words):
        record = stream.read(ENTRY_BYTES)
        if len(record) != ENTRY_BYTES:
            raise ValueError("slot checkpoint is truncated")
        key = int.from_bytes(record[:WORD_BYTES], "big")
        value = record[WORD_BYTES:]
        if key <= previous or not any(value):
            raise ValueError("slot checkpoint has unordered, duplicate or zero entries")
        entries.append((key, value.hex()))
        previous = key
    if stream.read(1):
        raise ValueError("slot checkpoint exceeds its authenticated word count")

    def build(start, stop):
        if stop - start == 1:
            return _leaf(*entries[start])
        first, last = entries[start][0], entries[stop - 1][0]
        # The first differing bit is 0 in the left subtree and 1 in the right.
        suffix_bits = (first ^ last).bit_length() - 1
        boundary = (last >> suffix_bits) << suffix_bits
        split = bisect_left(entries, boundary, start + 1, stop, key=itemgetter(0))
        return _branch(build(start, split), build(split, stop))

    tree = SlotTree(build(0, words)) if words else SlotTree()
    if tree.root != root:
        raise ValueError("slot checkpoint differs from the trusted root")
    return tree
