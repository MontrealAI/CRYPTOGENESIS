# Certified wide ERC-20 transfer from RC.13

This reader connects the uint256 quantity candidate to the signed block-8 transfer in the [original RC.13 vault evidence](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e774ecb600ad1b01e26dfa4d3a5cf739c2d74570/docs/evidence/value-transcendence/rc13-installed). Given adjacent trusted checkpoints, it checks the known contract runtime, independently derives the chain-bound asset ID, verifies the signed transaction and its ordered transfer log, and reconciles exact payer, recipient and total supply. It emitted a typed quantity of 128,000,000,000,000,000,000,000,000 atoms at six decimals. The existing native TEST scalar is outside the contract amount.

Local negative controls refused a one-atom overstatement, a substituted contract identity and a conflicting state root. The published claim selects a controlled TEST fixture and a block containing exactly one transaction.

## Reproduce

Authenticate the immutable RC.13 wheel as in [the installed wide-value fixture](../../../VALUE-TRANSCENDENCE-RC13.md), install its pinned Prague dependencies in a fresh environment, and extract the original signed archive. Stage the current `qualification/monetary` directory under `driver/qualification` to keep the rest of the runtime in the issued wheel. Select the claim SHA-256 from this reviewed source independently of the archive.

```sh
launch='import sys,runpy,qualification; qualification.__path__=[sys.argv.pop(1),*qualification.__path__]; runpy.run_module("qualification.monetary.certified_erc20_transfer",run_name="__main__")'
"$vault_python" -I -B -c "$launch" "$driver/qualification" \
  --archive "$evidence/vault/native/native-public" --claim "$trusted_claim" \
  --claim-sha256 60af9a81f3733fd45c82e939f565682c1bc6728f85994008d056f340abd0a2ec
```

The expected report is [receipt.json](receipt.json), SHA-256 `a7256b44d0927d960e6b86fa6a916d130e27aac9a2d8afcee73da0f2ea231eb1`. This read-only increment qualifies a precise settlement observation against the reviewed plain ERC-20 runtime. Combined multi-domain settlement and production wallet entry points are separate qualification work.
