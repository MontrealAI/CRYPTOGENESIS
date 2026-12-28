// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// Dedicated TEST escrow for one owner and one delegate. No shared token approvals.
contract Mandate {
    enum Kind { Pay, Invoke, Deploy }
    struct Rule {
        Kind kind;
        address target;
        bytes32 code;
        bytes32 input;
        uint64 start;
        uint64 end;
        uint64 unit;
        uint64 remaining;
        uint64 gasLimit;
        uint64 calls;
    }
    address public owner;
    address public delegate;
    uint256 public revision;
    uint256 public sequence;
    Rule public rule;
    bool private busy;

    event Changed(uint256 indexed revision, bytes32 policy);
    event Used(uint256 indexed revision, uint256 indexed sequence, address target, uint256 amount);

    constructor(address agent) payable {
        require(agent != address(0) && agent != msg.sender);
        owner = msg.sender;
        delegate = agent;
    }

    modifier control() {
        require(msg.sender == owner && !busy);
        _;
    }

    function replace(uint256 prior, Rule calldata next) external payable control {
        require(prior == revision && next.start <= next.end && next.end >= block.number);
        require(next.calls > 0 && next.remaining <= address(this).balance);
        require(next.target != address(this) && next.gasLimit > 0);
        if (next.kind == Kind.Deploy) {
            require(next.target == address(0) && next.code == 0);
        } else {
            require(next.target != address(0) && next.target.codehash == next.code);
            if (next.kind == Kind.Pay) {
                require(next.target.code.length == 0 && next.input == keccak256(""));
            } else {
                require(next.target.code.length > 0);
            }
        }
        rule = next;
        emit Changed(++revision, keccak256(abi.encode(next)));
    }

    // Emergency stop invalidates every outstanding request, including after restart.
    function stop() external control {
        delete rule;
        emit Changed(++revision, 0);
    }

    function reclaim() external control {
        require(rule.calls == 0);
        (bool ok,) = payable(owner).call{value: address(this).balance}("");
        require(ok);
    }

    function permits(uint256 version, uint256 ticket, uint256 amount, bytes calldata data)
        public view returns (bool)
    {
        Rule memory r = rule;
        return !busy && msg.sender == delegate && version == revision && ticket == sequence
            && r.start <= block.number && block.number <= r.end && r.calls > 0
            && amount <= r.unit && amount <= r.remaining && keccak256(data) == r.input
            && (r.kind == Kind.Deploy || r.target.codehash == r.code);
    }

    function execute(uint256 version, uint256 ticket, uint256 amount, bytes calldata data) external {
        require(permits(version, ticket, amount, data));
        busy = true;
        ++sequence;
        --rule.calls;
        rule.remaining -= uint64(amount);
        address target = rule.target;
        if (rule.kind == Kind.Deploy) {
            target = this.build{gas: rule.gasLimit}(amount, data);
        } else {
            (bool ok,) = target.call{gas: rule.gasLimit, value: amount}(data);
            require(ok);
        }
        emit Used(version, ticket, target, amount);
        busy = false;
    }

    function build(uint256 amount, bytes memory init) external returns (address created) {
        require(msg.sender == address(this) && busy);
        assembly { created := create(amount, add(init, 32), mload(init)) }
        require(created.code.length != 0);
    }
}

contract Register {
    mapping(address => uint256) public entries;
    function record() external { ++entries[msg.sender]; }
}
