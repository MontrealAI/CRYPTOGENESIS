#pragma version ==0.4.3
# SPDX-License-Identifier: MIT

variance: public(uint256)

@external
def record(expected: uint256, observed: uint256, scale: uint256) -> uint256:
    assert observed >= expected
    self.variance = (observed - expected) * scale
    return self.variance
