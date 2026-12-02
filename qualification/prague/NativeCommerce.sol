// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// Each caller allocates its own test balance to recipients in reviewed native transactions.
contract NativeEscrow {
    mapping(address => uint256) public deposits;
    event Deposit(address indexed account, uint256 amount);
    event Payment(address indexed account, address indexed recipient, uint256 amount);

    function fund() external payable {
        require(msg.value != 0);
        deposits[msg.sender] += msg.value;
        emit Deposit(msg.sender, msg.value);
    }

    function withdraw(address payable recipient, uint256 amount) external {
        require(recipient != address(0) && amount != 0);
        deposits[msg.sender] -= amount;
        (bool sent,) = recipient.call{value: amount}("");
        require(sent);
        emit Payment(msg.sender, recipient, amount);
    }
}
