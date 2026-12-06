"""Get bounded changes between two already authenticated EVM slot trees."""

from cryptogenesis.evm_storage_tree import BITS, LEAF_KIND, SlotTree, _first_difference, _side


def slot_map(tree):
    return {record["slot"]: record["value"] for _, record in tree.objects() if record["kind"] == LEAF_KIND}


def map_changes(previous, target):
    return {key: target.get(key) for key in previous.keys() | target.keys() if previous.get(key) != target.get(key)}


def scan_changes(before, after, *, maximum_updates):
    """Use full enumeration as the reference for the incremental traversal."""
    changed = map_changes(slot_map(before), slot_map(after))
    if len(changed) > maximum_updates:
        raise ValueError("slot delta exceeds its update budget")
    return changed


def changed_slots(before, after, *, maximum_updates):
    """Return the exact slot writes needed to reach `after` from `before`.

    Both trees must already have passed the caller's checkpoint verification.
    Equal commitments let the verifier skip a subtree even when the trees
    were restored separately. The caller still verifies the successor root
    when it applies the writes.
    """
    if type(before) is not SlotTree or type(after) is not SlotTree:
        raise ValueError("slot delta requires authenticated slot trees")
    if type(maximum_updates) is not int or maximum_updates < 0:
        raise ValueError("slot delta requires a nonnegative update budget")

    updates = {}

    def require_budget(count):
        if count > maximum_updates - len(updates):
            raise ValueError("slot delta exceeds its update budget")

    def emit_subtree(node, present):
        if node is None:
            return
        require_budget(node.count)
        pending = [node]
        while pending:
            entry = pending.pop()
            if entry.bit == BITS:
                updates[f"{entry.first:064x}"] = entry.value if present else None
            else:
                pending.extend((entry.right, entry.left))

    def compare(old, new):
        if old is None:
            emit_subtree(new, present=True)
            return
        if new is None:
            emit_subtree(old, present=False)
            return
        if old.root == new.root:
            return

        split = min(old.bit, new.bit)
        if _first_difference(old.first, new.first) < split:
            # The two roots cover disjoint prefixes.
            require_budget(old.count + new.count)
            emit_subtree(old, present=False)
            emit_subtree(new, present=True)
        elif old.bit == new.bit:
            if split == BITS:
                require_budget(1)
                updates[f"{new.first:064x}"] = new.value
            else:
                compare(old.left, new.left)
                compare(old.right, new.right)
        elif old.bit < new.bit:
            # The deeper root fits on one side of the shallower split.
            if _side(new.first, old.bit):
                emit_subtree(old.left, present=False)
                compare(old.right, new)
            else:
                compare(old.left, new)
                emit_subtree(old.right, present=False)
        elif _side(old.first, new.bit):
            emit_subtree(new.left, present=True)
            compare(old, new.right)
        else:
            compare(old, new.left)
            emit_subtree(new.right, present=True)

    compare(before._root, after._root)
    return updates
