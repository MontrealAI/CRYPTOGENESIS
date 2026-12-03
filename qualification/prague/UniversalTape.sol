// SPDX-License-Identifier: MIT
pragma solidity 0.8.30;

/// @notice A metered application interpreter with a sparse persistent tape.
contract UniversalTape {
    uint64 private constant MAX_STATE = (1 << 38) - 5;
    int64 private constant MAX_POSITION = 1 << 58;
    uint64 private constant MAX_COUNT = uint64(type(int64).max);
    uint64 private constant TAPE_BASE = 1 << 40;
    uint64 private constant CELLS = 31;
    address public immutable author;
    mapping(uint64 => uint64) private words;
    bool private started;
    uint64 private state;
    int64 private position;
    uint64 private steps;
    uint64 private pages;

    error InvalidInstruction();
    event Progress(uint64 steps, uint64 state);

    constructor() { author = msg.sender; }

    modifier configuring() {
        if (msg.sender != author || started) revert InvalidInstruction();
        _;
    }

    function rule(uint64 from, uint8 symbol, uint64 instruction) external configuring {
        if (from == 0 || from > MAX_STATE || symbol > 3 || instruction == 0 ||
            ((instruction - 1) >> 3) > MAX_STATE) revert InvalidInstruction();
        words[16 + 4 * from + symbol] = instruction;
    }

    function seed(int64 at, uint8 symbol) external configuring {
        if (symbol > 3) revert InvalidInstruction();
        writeCell(at, symbol);
    }

    function start(uint64 first, int64 at) external configuring {
        if (first == 0 || first > MAX_STATE) revert InvalidInstruction();
        coordinate(at);
        started = true;
        state = first;
        position = at;
    }

    function advance(uint64 budget) external returns (uint64 completed) {
        if (msg.sender != author || !started || budget == 0 || budget > 256) revert InvalidInstruction();
        while (completed < budget && state != 0) {
            uint64 instruction = words[16 + 4 * state + cell(position)];
            if (instruction == 0) {
                state = 0;
                break;
            }
            instruction -= 1;
            int64 nextPosition = position + ((instruction & 1) == 1 ? int64(1) : int64(-1));
            if (steps == MAX_COUNT) revert InvalidInstruction();
            coordinate(nextPosition);
            writeCell(position, uint8((instruction >> 1) & 3));
            position = nextPosition;
            state = instruction >> 3;
            steps += 1;
            completed += 1;
        }
        emit Progress(steps, state);
    }

    function inspect(uint64 field, int64 at) external view returns (int64) {
        if (field == 0) return int64(state);
        if (field == 1) return position;
        if (field == 2) return int64(steps);
        if (field == 3) return int64(uint64(cell(at)));
        if (field == 4) return int64(pages);
        revert InvalidInstruction();
    }

    function coordinate(int64 at) private pure returns (uint64) {
        if (at < -MAX_POSITION || at > MAX_POSITION) revert InvalidInstruction();
        return at >= 0 ? uint64(at) * 2 : uint64(-at) * 2 - 1;
    }

    function cell(int64 at) private view returns (uint8) {
        uint64 index = coordinate(at);
        return uint8((words[TAPE_BASE + index / CELLS] >> ((index % CELLS) * 2)) & 3);
    }

    function writeCell(int64 at, uint8 symbol) private {
        uint64 index = coordinate(at);
        uint64 shift = (index % CELLS) * 2;
        uint64 key = TAPE_BASE + index / CELLS;
        uint64 before = words[key];
        uint64 afterWrite = (before & ~(uint64(3) << shift)) | (uint64(symbol) << shift);
        if (before == 0 && afterWrite != 0) pages += 1;
        if (before != 0 && afterWrite == 0) pages -= 1;
        words[key] = afterWrite;
    }
}

contract UniversalTapeFactory {
    function create(bytes32 salt) external returns (address) {
        return address(new UniversalTape{salt: salt}());
    }
}

/// @notice Settle one funded obligation after a selected tape program halts.
contract TapeResultEscrow {
    UniversalTape public immutable tape;
    address payable public immutable beneficiary;
    int64 public immutable expectedSteps;
    bool public settled;

    error AcceptanceRequired();
    event Settled(address indexed beneficiary, uint256 amount);

    constructor(UniversalTape observed, address payable recipient, int64 steps) payable {
        if (address(observed).code.length == 0 || recipient == address(0) || steps <= 0 || msg.value == 0) {
            revert AcceptanceRequired();
        }
        tape = observed;
        beneficiary = recipient;
        expectedSteps = steps;
    }

    function release() external {
        if (msg.sender != beneficiary || settled || tape.inspect(0, 0) != 0 ||
            tape.inspect(2, 0) != expectedSteps) revert AcceptanceRequired();
        settled = true;
        uint256 amount = address(this).balance;
        (bool received,) = beneficiary.call{value: amount}("");
        if (!received) revert AcceptanceRequired();
        emit Settled(beneficiary, amount);
    }
}
