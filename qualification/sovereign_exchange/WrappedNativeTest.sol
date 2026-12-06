// SPDX-License-Identifier: Apache-2.0
pragma solidity 0.8.37;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {Address} from "@openzeppelin/contracts/utils/Address.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

contract WrappedNativeTest is ERC20, ReentrancyGuard {
    uint8 private immutable nativePrecision;

    constructor(uint8 precision) ERC20("Wrapped Native TEST", "WTEST") {
        require(precision <= 18, "Unsupported native precision");
        nativePrecision = precision;
    }

    function decimals() public view override returns (uint8) {
        return nativePrecision;
    }

    receive() external payable { deposit(); }

    function deposit() public payable {
        _mint(msg.sender, msg.value);
    }

    function withdraw(uint256 amount) external nonReentrant {
        _burn(msg.sender, amount);
        Address.sendValue(payable(msg.sender), amount);
    }
}
