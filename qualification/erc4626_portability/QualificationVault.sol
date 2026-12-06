// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC4626} from "@openzeppelin/contracts/token/ERC20/extensions/ERC4626.sol";

contract QualificationAsset is ERC20 {
    constructor() ERC20("Qualification Asset", "QVA") {
        _mint(msg.sender, 1_000_000);
    }

    function decimals() public pure override returns (uint8) {
        return 6;
    }
}

contract QualificationVault is ERC4626 {
    constructor(IERC20 underlying) ERC20("Qualification Vault Share", "QVS") ERC4626(underlying) {}
}
