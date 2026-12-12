// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// Valueless private TEST fixture for the ordinary Jobs success and worker
/// cancellation paths only. Not a general job manager or a production escrow.
contract Escrow184 {
    enum Phase { Absent, Open, Submitted, Approved, Accepted, Settled, Refunded }
    struct Job {
        uint64 amount;
        uint64 escrow;
        uint64 expires;
        Phase phase;
        bytes32[3] spec;
        bytes32[3] evidence;
        bytes32[3] verdict;
    }

    address payable public sponsor;
    address payable public worker;
    address public reviewer;
    address public arbiter;
    mapping(bytes32 => Job) private jobs;

    constructor(address payable s, address payable w, address r, address a) {
        require(block.chainid == 184184 && msg.sender == s);
        require(w != address(0) && r != address(0) && a != address(0));
        require(s != w && s != r && s != a && w != r && w != a && r != a);
        sponsor = s;
        worker = w;
        reviewer = r;
        arbiter = a;
    }

    function read(bytes32 id) external view returns (Job memory) {
        return jobs[id];
    }

    function fund(bytes32 id, uint64 expires, bytes32[3] calldata spec) external payable {
        Job storage j = jobs[id];
        require(msg.sender == sponsor && j.phase == Phase.Absent);
        require(expires >= block.number + 3 && expires <= block.number + 100000);
        require(msg.value != 0 && msg.value < 2**63);
        j.phase = Phase.Open;
        j.expires = expires;
        j.escrow = j.amount = uint64(msg.value);
        j.spec = spec;
    }

    function same(bytes32[3] storage a, bytes32[3] calldata b) private view returns (bool) {
        return a[0] == b[0] && a[1] == b[1] && a[2] == b[2];
    }

    function submit(bytes32 id, bytes32[3] calldata spec, bytes32[3] calldata evidence) external {
        Job storage j = jobs[id];
        require(msg.sender == worker && j.phase == Phase.Open && block.number <= j.expires);
        require(same(j.spec, spec));
        j.evidence = evidence;
        j.phase = Phase.Submitted;
    }

    function approve(bytes32 id, bytes32[3] calldata spec, bytes32[3] calldata evidence,
                     bytes32[3] calldata verdict) external {
        Job storage j = jobs[id];
        require(msg.sender == reviewer && j.phase == Phase.Submitted && block.number <= j.expires);
        require(same(j.spec, spec) && same(j.evidence, evidence));
        j.verdict = verdict;
        j.phase = Phase.Approved;
    }

    function accept(bytes32 id, bytes32[3] calldata spec, bytes32[3] calldata evidence,
                    bytes32[3] calldata verdict) external {
        Job storage j = jobs[id];
        require(msg.sender == sponsor && j.phase == Phase.Approved && block.number <= j.expires);
        require(same(j.spec, spec) && same(j.evidence, evidence) && same(j.verdict, verdict));
        j.phase = Phase.Accepted;
    }

    function settle(bytes32 id) external {
        Job storage j = jobs[id];
        require((msg.sender == worker || msg.sender == sponsor) && j.phase == Phase.Accepted);
        j.phase = Phase.Settled;
        uint64 amount = j.escrow;
        j.escrow = 0;
        (bool paid,) = worker.call{value: amount}("");
        require(paid);
    }

    function cancel(bytes32 id) external {
        Job storage j = jobs[id];
        require(msg.sender == worker && j.phase == Phase.Open);
        j.phase = Phase.Refunded;
        uint64 amount = j.escrow;
        j.escrow = 0;
        (bool paid,) = sponsor.call{value: amount}("");
        require(paid);
    }
}
