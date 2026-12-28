// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;
interface IFactory {
    function createPair(address first, address second) external returns (address);
}
/// TEST only. The factory is permissionless. No key, funds or privileged caller.
contract PairBootstrap {
    address public immutable pair;
    constructor(IFactory factory, address first, address second) {
        pair = factory.createPair(first, second);
        require(pair.code.length > 0);
    }
}
