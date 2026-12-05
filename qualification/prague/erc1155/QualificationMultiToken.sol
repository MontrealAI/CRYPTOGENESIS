// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

import {ERC1155} from "@openzeppelin/contracts/token/ERC1155/ERC1155.sol";
import {ERC1155Holder} from "@openzeppelin/contracts/token/ERC1155/utils/ERC1155Holder.sol";

contract QualificationMultiToken is ERC1155 {
    constructor() ERC1155("https://example.invalid/qualification/{id}.json") {
        uint256[] memory ids = new uint256[](2);
        uint256[] memory amounts = new uint256[](2);
        ids[0] = 11;
        ids[1] = 22;
        amounts[0] = 17;
        amounts[1] = 29;
        _mintBatch(msg.sender, ids, amounts, "");
    }
}

contract QualificationBatchHolder is ERC1155Holder {}
