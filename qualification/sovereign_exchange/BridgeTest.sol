// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {ERC20} from "@openzeppelin/contracts/token/ERC20/ERC20.sol";
import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

contract BridgeTestAsset is ERC20 {
    constructor() ERC20("Bridge Test Origin", "TEST-ORIGIN") {
        require(block.chainid == 1337 || block.chainid == 11155111, "Test origin only");
        _mint(msg.sender, 1_000_000_000);
    }

    function decimals() public pure override returns (uint8) { return 6; }
}

contract BridgeTestEscrow is ReentrancyGuard {
    using SafeERC20 for IERC20;
    IERC20 public immutable token;
    address public immutable releaseAuthority;
    bytes32 public immutable destination;
    mapping(bytes32 => bool) public locked;
    mapping(bytes32 => bool) public released;

    event Locked(bytes32 indexed id, address indexed sender, address indexed recipient, uint256 amount);
    event Released(bytes32 indexed claim, address indexed receiver, uint256 amount);

    constructor(IERC20 fixture, address authority, bytes32 destinationDomain) {
        require(block.chainid == 1337 || block.chainid == 11155111, "Test origin only");
        require(address(fixture).codehash == keccak256(type(BridgeTestAsset).runtimeCode), "Test token only");
        require(authority != address(0) && destinationDomain != bytes32(0), "Strict route required");
        token = fixture;
        releaseAuthority = authority;
        destination = destinationDomain;
    }

    function lock(bytes32 nonce, address recipient, uint256 amount) external nonReentrant {
        bytes32 id = keccak256(abi.encode(address(this), block.chainid, msg.sender, nonce));
        require(!locked[id] && amount != 0 && recipient != address(0), "Invalid or repeated lock");
        locked[id] = true;
        uint256 before = token.balanceOf(address(this));
        token.safeTransferFrom(msg.sender, address(this), amount);
        require(token.balanceOf(address(this)) == before + amount, "Incorrect escrow credit");
        emit Locked(id, msg.sender, recipient, amount);
    }

    function release(bytes32 claim, address receiver, uint256 amount) external nonReentrant {
        require(msg.sender == releaseAuthority, "Release authority required");
        require(claim != bytes32(0) && !released[claim] && amount != 0 && receiver != address(0), "Invalid release");
        released[claim] = true;
        uint256 beforeEscrow = token.balanceOf(address(this));
        uint256 beforeReceiver = token.balanceOf(receiver);
        token.safeTransfer(receiver, amount);
        require(token.balanceOf(address(this)) + amount == beforeEscrow
            && token.balanceOf(receiver) == beforeReceiver + amount, "Incorrect escrow debit");
        emit Released(claim, receiver, amount);
    }
}

// The RC.12 candidate relies on an explicitly scoped TEST attester for external receipts.
// Native holders control cancellation and redemption. Any actor can complete an admitted issue.
contract BridgeTestSettlement is ERC20 {
    enum DepositState { None, Pending, Issued, RefundPending, Refunded }
    struct Deposit { bytes32 sourceOwner; address recipient; uint256 amount; DepositState state; }
    struct Claim { bytes32 receiver; uint256 amount; bytes32 refundOf; bytes32 releaseEvidence; }
    mapping(bytes32 => Deposit) public deposits;
    mapping(bytes32 => Claim) public claims;
    mapping(bytes32 => bool) public consumedReleases;
    uint256 public reserve;
    uint256 public pending;
    uint256 public owed;
    address public immutable attester;
    bytes32 public immutable route;
    uint256 public immutable scale;

    event Admitted(bytes32 indexed id, address indexed recipient, uint256 amount);
    event PayoutRequested(bytes32 indexed claim, bytes32 indexed receiver, uint256 sourceAmount);
    event PayoutConfirmed(bytes32 indexed claim, bytes32 indexed evidence);

    constructor(address verifier, bytes32 sourceRoute, uint8 sourceDecimals) ERC20("Bridged Test Claim", "TEST-CLAIM") {
        require(verifier != address(0) && sourceRoute != bytes32(0) && sourceDecimals <= decimals(), "Invalid route");
        attester = verifier;
        route = sourceRoute;
        scale = 10 ** (decimals() - sourceDecimals);
    }

    modifier withConservation() {
        _;
        assert(reserve == pending + owed + totalSupply());
    }

    function admit(bytes32 id, bytes32 sourceOwner, address recipient, uint256 sourceAmount) external withConservation {
        require(msg.sender == attester, "Source evidence authority required");
        require(id != bytes32(0) && deposits[id].state == DepositState.None, "Invalid or repeated source event");
        require(recipient != address(0) && sourceOwner != bytes32(0) && sourceAmount != 0, "Incomplete entitlement");
        uint256 amount = sourceAmount * scale;
        deposits[id] = Deposit(sourceOwner, recipient, amount, DepositState.Pending);
        reserve += amount;
        pending += amount;
        emit Admitted(id, recipient, amount);
    }

    function issue(bytes32 id) external withConservation {
        Deposit storage order = deposits[id];
        require(order.state == DepositState.Pending, "Deposit is not pending");
        order.state = DepositState.Issued;
        pending -= order.amount;
        _mint(order.recipient, order.amount);
    }

    function cancel(bytes32 id) external withConservation {
        Deposit storage order = deposits[id];
        require(order.state == DepositState.Pending && order.recipient == msg.sender, "Refund is unavailable");
        order.state = DepositState.RefundPending;
        pending -= order.amount;
        bytes32 claim = keccak256(abi.encode(address(this), route, uint8(0), id));
        _queue(claim, order.sourceOwner, order.amount, id);
    }

    function redeem(bytes32 nonce, bytes32 receiver, uint256 amount) external withConservation {
        require(receiver != bytes32(0) && amount != 0 && amount % scale == 0, "Nonrepresentable redemption");
        bytes32 claim = keccak256(abi.encode(address(this), route, uint8(1), msg.sender, nonce));
        _burn(msg.sender, amount);
        _queue(claim, receiver, amount, bytes32(0));
    }

    function _queue(bytes32 id, bytes32 receiver, uint256 amount, bytes32 refundOf) private {
        require(claims[id].amount == 0, "Payout already requested");
        claims[id] = Claim(receiver, amount, refundOf, bytes32(0));
        owed += amount;
        emit PayoutRequested(id, receiver, amount / scale);
    }

    function confirmRelease(bytes32 id, bytes32 evidence, bytes32 receiver, uint256 sourceAmount) external withConservation {
        require(msg.sender == attester, "Source evidence authority required");
        Claim storage claim = claims[id];
        require(claim.amount != 0 && claim.releaseEvidence == bytes32(0), "Payout is not pending");
        require(evidence != bytes32(0) && !consumedReleases[evidence], "Release evidence already used or empty");
        require(receiver == claim.receiver && sourceAmount == claim.amount / scale, "Release differs from the claim");
        consumedReleases[evidence] = true;
        claim.releaseEvidence = evidence;
        if (claim.refundOf != bytes32(0)) deposits[claim.refundOf].state = DepositState.Refunded;
        owed -= claim.amount;
        reserve -= claim.amount;
        emit PayoutConfirmed(id, evidence);
    }
}
