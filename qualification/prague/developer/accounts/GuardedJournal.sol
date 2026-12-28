// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
import "@openzeppelin/contracts/security/ReentrancyGuard.sol";

contract GuardedJournal is ReentrancyGuard {
    address public account;
    uint256 public value;
    event Recorded(uint256 next);
    constructor(address controller) { account = controller; }

    function set(uint256 next) external nonReentrant {
        require(msg.sender == account, "account only");
        try this.probe() { revert("guard failed"); }
        catch Error(string memory reason) {
            require(keccak256(bytes(reason)) == keccak256("ReentrancyGuard: reentrant call"), "unexpected rejection");
        }
        value = next;
        emit Recorded(next);
    }

    function probe() external nonReentrant {
        require(msg.sender == address(this), "self only");
    }
}
