// SPDX-License-Identifier: MIT
pragma solidity 0.8.37;

contract MultiAsset {
    struct Asset {
        uint64 kind;
        uint64 cap;
        uint64 issued;
        uint64 live;
        mapping(address => uint64) balances;
    }

    mapping(uint64 => Asset) assets;
    event Changed(uint64 indexed operation, uint64 indexed asset, uint64 other);

    function action(uint64 op, uint64 id, uint64 other, uint64 amount) external returns (uint64) {
        require(id > 0 && id <= 1024 && amount > 0 && amount <= uint64(type(int64).max));
        Asset storage a = assets[id];
        bool issuer = msg.sender == address(1);
        if (op == 1) {
            require(issuer && a.cap == 0 && other >= 1 && other <= 3 && (other == 1 || amount == 1));
            a.kind = other;
            a.cap = amount;
        } else {
            require(a.cap != 0 && other > 0 && other <= 4);
            address target = address(uint160(other));
            if (op == 2) {
                require(issuer && amount <= a.cap - a.issued);
                a.issued += amount;
                a.live += amount;
                a.balances[target] += amount;
            } else if (op == 3) {
                require(a.kind != 3 && msg.sender != target && uint160(msg.sender) >= 1 && uint160(msg.sender) <= 4);
                a.balances[msg.sender] -= amount;
                a.balances[target] += amount;
            } else if (op == 4) {
                require(issuer && a.kind == 3);
                a.balances[target] -= amount;
                a.live -= amount;
            } else {
                revert();
            }
        }
        emit Changed(op, id, other);
        return 1;
    }

    function inspect(uint64 id, address holder) external view returns (uint64, uint64, uint64, uint64, uint64) {
        Asset storage a = assets[id];
        return (a.cap, a.kind, a.issued, a.live, a.balances[holder]);
    }
}
