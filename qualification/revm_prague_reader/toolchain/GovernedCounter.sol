// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {OwnableUpgradeable} from "@openzeppelin/contracts-upgradeable/access/OwnableUpgradeable.sol";
import {UUPSUpgradeable} from "@openzeppelin/contracts/proxy/utils/UUPSUpgradeable.sol";

contract GovernedCounter is OwnableUpgradeable, UUPSUpgradeable {
    uint256 public count;

    constructor() {
        _disableInitializers();
    }

    function initialize(address owner, uint256 initialCount) external initializer {
        __Ownable_init(owner);
        count = initialCount;
    }

    function revision() external pure virtual returns (uint256) {
        return 1;
    }

    function increment() external onlyOwner {
        ++count;
    }

    function _authorizeUpgrade(address) internal override onlyOwner {}
}

contract GovernedCounterV2 is GovernedCounter {
    function revision() external pure override returns (uint256) {
        return 2;
    }
}
