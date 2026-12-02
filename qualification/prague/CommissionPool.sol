// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// One native-funded procurement round. A published roster commits to every
/// beneficiary, acceptance specification and amount before reviewers can act.
contract CommissionPool {
    bytes32 public root;
    uint64 public allocated;
    uint32 public count;
    uint64 public expiry;
    address payable public sponsor;
    address public reviewerA;
    address public reviewerB;
    uint8 public pendingCount;
    bool public closed;
    mapping(uint32 => bytes32) public pending;
    mapping(uint32 => uint256) private paidWords;

    event Submitted(uint32 indexed index, bytes32 evidence);
    event Paid(uint32 indexed index, address indexed payee, uint64 amount, bytes32 evidence);
    event Refunded(uint256 amount);

    function nativePrincipal(address account) private pure returns (bool) {
        return uint160(account) >> 64 == 0xffffffffffffffffffffff01 && uint64(uint160(account)) != 0;
    }

    constructor(bytes32 commitment, uint64 total, uint32 seats, uint64 until, address first, address second) payable {
        require(commitment != 0 && total != 0 && msg.value == total && seats != 0 && seats <= 8192);
        require(until > block.number && nativePrincipal(msg.sender) && nativePrincipal(first) && nativePrincipal(second));
        require(first != second && msg.sender != first && msg.sender != second);
        root = commitment;
        allocated = total;
        count = seats;
        expiry = until;
        sponsor = payable(msg.sender);
        reviewerA = first;
        reviewerB = second;
    }

    function paid(uint32 index) public view returns (bool) {
        return paidWords[index >> 8] & (uint256(1) << (index & 255)) != 0;
    }

    // Hash domains and fixed widths match qualification.commission_pool. Padding
    // leaves have zero sum and use a distinct domain with the position encoded.
    function review(uint32 index, address payable payee, bytes32 spec, uint64 amount, bytes32 evidence,
                    bytes32[13] calldata hashes, uint64[13] calldata sums) external {
        require(!closed && block.number < expiry && index < count && !paid(index));
        require(nativePrincipal(payee) && payee != sponsor && payee != reviewerA && payee != reviewerB);
        require(amount != 0 && spec != 0 && evidence != 0 && (msg.sender == reviewerA || msg.sender == reviewerB));
        bytes32 h = sha256(abi.encodePacked(bytes1(0), index, payee, spec, amount));
        uint64 s = amount;
        for (uint32 i = 0; i < 13; i++) {
            if ((index >> i) & 1 == 0) {
                h = sha256(abi.encodePacked(bytes1(0x01), h, s, hashes[i], sums[i]));
            } else {
                h = sha256(abi.encodePacked(bytes1(0x01), hashes[i], sums[i], h, s));
            }
            s += sums[i];
        }
        require(h == root && s == allocated);
        if (msg.sender == reviewerA) {
            require(pending[index] == 0 && pendingCount < 32);
            pending[index] = evidence;
            pendingCount++;
            emit Submitted(index, evidence);
        } else {
            require(pending[index] == evidence);
            delete pending[index];
            pendingCount--;
            paidWords[index >> 8] |= uint256(1) << (index & 255);
            (bool ok,) = payee.call{value: amount}("");
            require(ok);
            emit Paid(index, payee, amount, evidence);
        }
    }

    function disallow(uint32 index) external {
        require(!closed && (msg.sender == reviewerA || msg.sender == reviewerB) && pending[index] != 0);
        delete pending[index];
        pendingCount--;
    }

    function refund() external {
        require(msg.sender == sponsor && block.number >= expiry && !closed);
        closed = true;
        uint256 remainder = address(this).balance;
        (bool ok,) = sponsor.call{value: remainder}("");
        require(ok);
        emit Refunded(remainder);
    }
}
