// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ERC20Burnable} from "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol";
import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {ERC721} from "@openzeppelin/contracts/token/ERC721/ERC721.sol";

// Disposable TEST fixtures only. No backing, redemption or production authority.
abstract contract TestIssuer {
    address private issuer = msg.sender;
    modifier onlyIssuer() {
        require(msg.sender == issuer, "issuer only");
        _;
    }
}

contract TestUnits is ERC20Burnable, TestIssuer {
    constructor() ERC20("Valueless TEST", "VTEST") {}
    function mint(address to, uint256 amount) external onlyIssuer {
        _mint(to, amount);
    }
}

contract TestCollection is ERC721, TestIssuer {
    constructor() ERC721("TEST Collection", "TNFT") {}
    function mint(address to, uint256 id) external onlyIssuer {
        _safeMint(to, id);
    }
    function _baseURI() internal pure override returns (string memory) {
        return "https://example.invalid/test/";
    }
}
