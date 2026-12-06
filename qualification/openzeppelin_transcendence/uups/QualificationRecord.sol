// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {OwnableUpgradeable} from "@openzeppelin/contracts-upgradeable/access/OwnableUpgradeable.sol";
import {UUPSUpgradeable} from "@openzeppelin/contracts-upgradeable/proxy/utils/UUPSUpgradeable.sol";
import {ERC1967Proxy} from "@openzeppelin/contracts/proxy/ERC1967/ERC1967Proxy.sol";

contract QualificationRecordV1 is OwnableUpgradeable, UUPSUpgradeable {
    uint256 public recordedUnits;

    constructor() {
        _disableInitializers();
    }

    function initialize(address initialOwner, uint256 initialUnits) external initializer {
        __Ownable_init(initialOwner);
        recordedUnits = initialUnits;
    }

    function _authorizeUpgrade(address) internal override onlyOwner {}
}

contract QualificationRecordV2 is QualificationRecordV1 {
    uint256 public sequence;

    function initializeV2(uint256 initialSequence) external reinitializer(2) onlyOwner {
        sequence = initialSequence;
    }
}
