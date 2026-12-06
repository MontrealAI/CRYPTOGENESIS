// SPDX-License-Identifier: Apache-2.0
pragma solidity 0.8.37;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";

interface V2Factory {
    function createPair(address first, address second) external returns (address);
}

/// Route initial pair deployment through the higher native creation gas limit.
contract PoolCreation {
    address public immutable pair;

    constructor(address factory, address first, address second) {
        pair = V2Factory(factory).createPair(first, second);
    }
}

/// Isolated, fixed-supply qualification asset with no privileged mint or rescue.
contract TestAsset is ERC20 {
    uint8 private immutable denomination;

    constructor(string memory ticker, uint8 precision, uint256 supply) ERC20(ticker, ticker) {
        denomination = precision;
        _mint(msg.sender, supply);
    }

    function decimals() public view override returns (uint8) {
        return denomination;
    }
}
