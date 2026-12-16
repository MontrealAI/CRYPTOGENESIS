"""Transfer bounded pages from a revalidated replica, with no flat history manifest."""
from segments import PAGE, key, canonical, require


def transfer(dst, height, root, read_page, fetch):
    """Pass a trusted target separately. Calls consume only one page and one triple at a time."""
    key(root)
    require(type(height) is int and 0 < height and dst.verified <= height, 'Regression')
    first = dst.verified + 1
    while first <= height:
        n = min(PAGE, height - first + 1)
        last = first + n - 1
        data = read_page(first,n)
        require(len(canonical(data)['triples']) == n, 'Short page')
        dst.append(data,fetch,(last,root) if last == height else None)
        first = last + 1
    dst.confirm(height,root)
    return dict(scope='Historical TEST only',height=height,root=root,tip=dst.node.chain.tip)
