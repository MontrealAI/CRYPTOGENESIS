"""Check only the external framing. No ledger, key, opening or signature."""
from io import BytesIO
from types import SimpleNamespace


def check_frames():
    normal, expanded = ledger.MAX_BYTES, ledger.EXPANDED_TEST_ROUND_BYTES
    dummy = SimpleNamespace(chain=SimpleNamespace(round_envelope_budget=expanded))

    def reject(command, seat=dummy):
        try:
            request(BytesIO(command), seat)
        except ValueError:
            return
        raise AssertionError('Accepted out-of-scope frame')

    frame = {'data': ['x' * 250000] * 12 + ['']}
    frame['data'][-1] = 'x' * (expanded - len(canonical(frame, max_bytes=expanded)))
    body = canonical(frame, max_bytes=expanded)
    assert len(body) == expanded
    assert request(BytesIO(b''), None) is None
    assert request(BytesIO(b'["poll",[]]\n'), dummy) == ('poll', [[]])
    wire = b'["poll",' + body + b']\n'
    op, args = request(BytesIO(wire), dummy)
    assert op == 'poll' and args == [[body.decode('ascii')]]
    accept = b'["accept",' + body + b',[]]\n'
    assert request(BytesIO(accept), dummy) == ('accept', [frame, []])
    for data in (wire, accept):
        reject(data, None)
        reject(data, SimpleNamespace(chain=SimpleNamespace(round_envelope_budget=normal)))
        reject(data.replace(b'{"data":', b'{"datax":'))
        reject(data[:-1])
    reject(b'["accept",{},' + body + b']\n')
    reject(b'["measure",' + body + b']\n')
    reject(b'["poll",{"a":true,"a":false}]\n')
    reject(b' ' * (normal + expanded + 130) + b'\n')
    return True


if not __debug__ or not check_frames():
    raise RuntimeError('frame checks unavailable')
