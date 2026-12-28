// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

contract Journal {
    event Recorded(address indexed writer, uint256 previous, uint256 current);
    uint256 public value;
    function record(uint256 next) external {
        emit Recorded(msg.sender, value, next);
        value = next;
    }
}
