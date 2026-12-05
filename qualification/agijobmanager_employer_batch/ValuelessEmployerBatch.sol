// SPDX-License-Identifier: MIT
pragma solidity 0.8.37;

import {IERC20} from "@openzeppelin/contracts/token/ERC20/IERC20.sol";
import {SafeERC20} from "@openzeppelin/contracts/token/ERC20/utils/SafeERC20.sol";
import {IERC721Receiver} from "@openzeppelin/contracts/token/ERC721/IERC721Receiver.sol";
import {ReentrancyGuard} from "@openzeppelin/contracts/security/ReentrancyGuard.sol";

interface IJobManager {
    function usdcToken() external view returns (address);
    function nextJobId() external view returns (uint256);
    function createJob(string calldata spec, uint256 payout, uint256 duration, string calldata details) external;
    function cancelJob(uint256 jobId) external;
    function acceptJob(uint256 jobId) external;
    function disputeJob(uint256 jobId) external;
    function safeTransferFrom(address from, address to, uint256 tokenId) external;
    function getJobCore(uint256 jobId) external view returns (
        address employer, address assignedAgent, uint256 payout, uint256 duration,
        uint256 assignedAt, bool completed, bool disputed, bool expired, uint8 agentPayoutPct
    );
}

/// @notice Single-employer, valueless prototype. The Manager records this contract as the employer.
contract ValuelessEmployerBatch is IERC721Receiver, ReentrancyGuard {
    using SafeERC20 for IERC20;

    error WrongBinding();
    error WrongOwner();
    error InvalidBatch();
    error IncorrectSettlement();

    uint256 public constant MAX_BATCH = 6;
    uint256 public constant MAX_SPEC_BYTES = 96;
    uint256 public constant MAX_DETAILS_BYTES = 128;
    // Exact deployed MockERC20 from the v1.20.2 frozen Solidity build.
    bytes32 public constant MOCK_RUNTIME_HASH = 0xd229d0795b746fa19c7bb8f53a25c43cc548da80ba138f503c7affd6ceb4b020;

    address public immutable owner;
    IJobManager public immutable manager;
    IERC20 public immutable token;
    bytes32 public immutable managerRuntimeHash;

    struct Job {
        string spec;
        uint256 payout;
        uint256 duration;
        string details;
    }

    event BatchCreated(uint256 indexed firstJobId, uint256 count, uint256 escrow);
    event BatchCanceled(uint256 count, uint256 refund);

    constructor(address manager_, address token_, bytes32 managerRuntimeHash_) {
        if (block.chainid != 1337 || token_.codehash != MOCK_RUNTIME_HASH
            || manager_.code.length == 0 || manager_.codehash != managerRuntimeHash_
            || IJobManager(manager_).usdcToken() != token_) revert WrongBinding();
        owner = msg.sender;
        manager = IJobManager(manager_);
        token = IERC20(token_);
        managerRuntimeHash = managerRuntimeHash_;
    }

    modifier onlyOwner() {
        if (msg.sender != owner) revert WrongOwner();
        if (block.chainid != 1337 || address(manager).codehash != managerRuntimeHash
            || address(token).codehash != MOCK_RUNTIME_HASH) revert WrongBinding();
        _;
    }

    function createJobs(Job[] calldata jobs) external onlyOwner nonReentrant returns (uint256 firstJobId) {
        _checkLength(jobs.length);
        uint256 total;
        for (uint256 i; i < jobs.length; ++i) {
            Job calldata job = jobs[i];
            if (job.payout == 0 || job.duration == 0 || bytes(job.spec).length > MAX_SPEC_BYTES
                || bytes(job.details).length > MAX_DETAILS_BYTES) revert InvalidBatch();
            total += job.payout;
        }
        uint256 balance = _fund(total);
        firstJobId = manager.nextJobId();
        for (uint256 i; i < jobs.length; ++i) {
            Job calldata job = jobs[i];
            manager.createJob(job.spec, job.payout, job.duration, job.details);
        }
        if (manager.nextJobId() != firstJobId + jobs.length) revert IncorrectSettlement();
        _checkSpend(balance);
        emit BatchCreated(firstJobId, jobs.length, total);
    }

    function cancelJobs(uint256[] calldata jobs) external onlyOwner nonReentrant {
        _checkLength(jobs.length);
        uint256 balance = token.balanceOf(address(this));
        uint256 refund;
        for (uint256 i; i < jobs.length; ++i) {
            refund += _payout(jobs[i]);
            manager.cancelJob(jobs[i]);
        }
        if (token.balanceOf(address(this)) != balance + refund) revert IncorrectSettlement();
        _payOwner(refund);
        emit BatchCanceled(jobs.length, refund);
    }

    function acceptJob(uint256 jobId) external onlyOwner nonReentrant {
        manager.acceptJob(jobId);
    }

    function disputeJob(uint256 jobId, uint256 exactBond) external onlyOwner nonReentrant {
        if (exactBond == 0 || exactBond > _payout(jobId)) revert InvalidBatch();
        uint256 balance = _fund(exactBond);
        manager.disputeJob(jobId);
        _checkSpend(balance);
    }

    /// @notice Collect refunds sent by the fixed Manager outside the batch cancellation call.
    function collectTokenBalance() external onlyOwner nonReentrant {
        _payOwner(token.balanceOf(address(this)));
    }

    function collectCompletionNFT(uint256 tokenId) external onlyOwner nonReentrant {
        manager.safeTransferFrom(address(this), owner, tokenId);
    }

    function onERC721Received(address, address from, uint256, bytes calldata) external view returns (bytes4) {
        if (msg.sender != address(manager) || from != address(0)) revert WrongBinding();
        return IERC721Receiver.onERC721Received.selector;
    }

    function _payout(uint256 jobId) private view returns (uint256 payout) {
        address employer;
        (employer,, payout,,,,,,) = manager.getJobCore(jobId);
        if (employer != address(this)) revert WrongBinding();
    }

    function _fund(uint256 total) private returns (uint256 balance) {
        if (total == 0 || total == type(uint256).max) revert InvalidBatch();
        balance = token.balanceOf(address(this));
        if (token.allowance(owner, address(this)) == type(uint256).max) revert InvalidBatch();
        if (token.allowance(address(this), address(manager)) != 0) revert IncorrectSettlement();
        token.safeTransferFrom(owner, address(this), total);
        if (token.balanceOf(address(this)) != balance + total) revert IncorrectSettlement();
        token.forceApprove(address(manager), total);
    }

    function _checkSpend(uint256 balance) private view {
        if (token.balanceOf(address(this)) != balance || token.allowance(address(this), address(manager)) != 0) {
            revert IncorrectSettlement();
        }
    }

    function _payOwner(uint256 amount) private {
        uint256 beforeBalance = token.balanceOf(owner);
        token.safeTransfer(owner, amount);
        if (token.balanceOf(owner) != beforeBalance + amount) revert IncorrectSettlement();
    }

    function _checkLength(uint256 length) private pure {
        if (length == 0 || length > MAX_BATCH) revert InvalidBatch();
    }
}
