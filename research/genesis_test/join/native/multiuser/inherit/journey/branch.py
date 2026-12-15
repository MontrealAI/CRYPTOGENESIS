"""Private worker adapter. A typed, bounded expression tree with no loops or calls."""
def expression(raw, operands=None):
    code = _decode_base64(raw, native.MAX_CODE)
    if not code.startswith(HEADER[:8]) or code == HEADER[:8]:
        raise ledger.LedgerError("module rejected by the isolated Compute profile")
    if not code.startswith(HEADER):
        raise isolation.WorkerUnavailable('Unqualified Wasm layout')
    suffix = code[len(HEADER):]
    ops = suffix[4:-1]
    n = len(ops)
    if n > 120 or suffix != bytes((n+4,1,n+2,0)) + ops + b'\x0b':
        raise isolation.WorkerUnavailable('Unqualified Wasm encoding')

    def require_code(test):
        if not test:
            raise isolation.WorkerUnavailable('Unqualified control flow or operand')

    def segment(i, stop, level):
        require_code(level <= 8)
        depth = fuel = 0
        while i < n and ops[i] != stop:
            op = ops[i]
            i += 1
            if op == 0x20:
                require_code(i<n and ops[i]<5)
                local = ops[i]
                i += 1
                if ops[i:i+3] == b'\x50\x04\x7e':
                    # local.get, i64.eqz, if (result i64). Validate BOTH arms,
                    # debit only the executed arm. No cross-arm stack access.
                    i,yes = segment(i+3,0x05,level+1)
                    i,no = segment(i,0x0b,level+1)
                    fuel += 2 + (yes if operands is None or operands[local]==0 else no)
                depth += 1
            elif op == 0x42:
                require_code(i<n and ops[i]<128)
                i += 1
                depth += 1
            elif op==0x01:
                continue
            elif 0x79<=op<=0x7b or 0xc2<=op<=0xc4:
                require_code(depth>=1)
            elif 0x7c<=op<=0x8a:
                require_code(depth>=2)
                depth-=1
            else:
                raise isolation.WorkerUnavailable('Unqualified instruction')
            fuel += 1
        require_code(depth==1 and (i<n if stop is not None else i==n))
        return i+(stop is not None),fuel

    return 1+segment(0,None,0)[1]

