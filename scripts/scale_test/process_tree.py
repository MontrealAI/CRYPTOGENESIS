"""Index one /proc observation. Preserve the existing depth-first sample order."""

def descendants(pid, observed):
    children = {}
    for child, (_, stat) in observed.items():
        children.setdefault(int(stat[1]), []).append(child)
    pending = [pid]
    seen = set()
    while pending:
        item = pending.pop()
        if item not in observed:
            continue
        if item in seen:
            raise ValueError("inconsistent process tree")
        seen.add(item)
        pending.extend(children.get(item, ()))
        yield item
