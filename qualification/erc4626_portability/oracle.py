"""Integer accounting oracle for the registered ERC-4626 workload."""


def ceiling(numerator, denominator):
    return (numerator + denominator - 1) // denominator


def expectations(plan):
    roles = tuple(plan["roles"])
    assets = dict.fromkeys((*roles, "vault"), 0)
    shares = dict.fromkeys(roles, 0)
    allowance = dict.fromkeys(("alice", "bob"), 0)
    delegation = 0
    rows = {}

    for case, actor, target, signature, args, status in plan["operations"]:
        method = signature.split("(")[0]
        returned, quote, error = None, None, None
        if case == "deploy-asset":
            assets[actor] = plan["initial_asset_supply"]
            logs = [["asset", "Transfer", "zero", actor, assets[actor]]]
        elif case == "deploy-vault":
            logs = []
        elif method == "transfer":
            receiver, amount = args
            assets[actor] -= amount
            assets[receiver] += amount
            returned = 1
            logs = [[target, "Transfer", actor, receiver, amount]]
        elif method == "approve":
            spender, amount = args
            if target == "asset":
                assert spender == "vault"
                allowance[actor] = amount
            else:
                assert actor == "alice" and spender == "delegate"
                delegation = amount
            returned = 1
            logs = [[target, "Approval", actor, spender, amount]]
        elif method in ("deposit", "mint"):
            amount, receiver = args
            virtual_assets, virtual_shares = assets["vault"] + 1, sum(shares.values()) + 1
            if method == "deposit":
                deposited, minted = amount, amount * virtual_shares // virtual_assets
                returned, quote = minted, ("previewDeposit(uint256)", amount, minted)
            else:
                deposited, minted = ceiling(amount * virtual_assets, virtual_shares), amount
                returned, quote = deposited, ("previewMint(uint256)", amount, deposited)
            assert allowance[actor] >= deposited and assets[actor] >= deposited
            allowance[actor] -= deposited
            assets[actor] -= deposited
            assets["vault"] += deposited
            shares[receiver] += minted
            logs = [["asset", "Transfer", actor, "vault", deposited],
                    ["vault", "Transfer", "zero", receiver, minted],
                    ["vault", "Deposit", actor, receiver, deposited, minted]]
        else:
            amount, receiver, owner = args
            virtual_assets, virtual_shares = assets["vault"] + 1, sum(shares.values()) + 1
            if method == "withdraw":
                received, burned = amount, ceiling(amount * virtual_shares, virtual_assets)
                returned, quote = burned, ("previewWithdraw(uint256)", amount, burned)
            else:
                assert method == "redeem"
                received, burned = amount * virtual_assets // virtual_shares, amount
                returned, quote = received, ("previewRedeem(uint256)", amount, received)
            if actor != owner and delegation < burned:
                error, returned = ("ERC20InsufficientAllowance(address,uint256,uint256)", actor, delegation, burned), None
                logs = []
            else:
                if actor != owner:
                    delegation -= burned
                assert shares[owner] >= burned and assets["vault"] >= received
                shares[owner] -= burned
                assets["vault"] -= received
                assets[receiver] += received
                logs = [["vault", "Transfer", owner, "zero", burned],
                        ["asset", "Transfer", "vault", receiver, received],
                        ["vault", "Withdraw", actor, receiver, owner, received, burned]]
        assert (error is None) == bool(status)
        assert sum(assets.values()) == plan["initial_asset_supply"]
        rows[case] = {"status": status, "return": returned, "quote": quote, "error": error, "logs": logs,
                      "asset": assets.copy(), "shares": shares.copy(), "asset_allowance": allowance.copy(),
                      "delegated_shares": delegation, "share_supply": sum(shares.values())}
    assert rows["redeem-alice"]["share_supply"] == 0 and rows["redeem-alice"]["asset"]["vault"] == 1
    return rows
