// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// A bounded calibration sum. Every depth after the entry uses an external
/// call to this exact contract; all accepted state and event changes are atomic.
contract FrameCalibration {
    address public operator;
    uint64 public total;
    uint32 public runs;
    uint8 public constant MAX_FRAMES = 12;

    event Trace(uint8 depth, bool returning);

    constructor() {
        operator = msg.sender;
    }

    function run(uint8 frames, uint8 budget, uint64 expectedDelta) external {
        require(msg.sender == operator && frames > 0 && frames <= MAX_FRAMES);
        require(budget > 0 && budget <= MAX_FRAMES);
        uint64 before = total;
        record(1, frames, budget);
        require(total - before == expectedDelta);
        runs++;
    }

    function visit(uint8 depth, uint8 frames, uint8 budget) external {
        require(msg.sender == address(this));
        record(depth, frames, budget);
    }

    function record(uint8 depth, uint8 frames, uint8 budget) private {
        require(depth <= budget);
        emit Trace(depth, false);
        total += depth;
        if (depth < frames) {
            this.visit(depth + 1, frames, budget);
        }
        emit Trace(depth, true);
    }
}
