# AGIJobManager v1.20.2 isolated V5 constructor review

A fresh V5 fixture deployed the exact released MockERC20 and certified it at height 6. A keyless replay reproduced the head, governor account policy, runtime commitment, six decimals and zero token supply. The token's CREATE consumed 389,791 execution gas and 392,330 valueless TEST. No AGIJobManager contract was compiled or deployed for this staged configuration.

| Review coordinate | Exact value |
| --- | --- |
| Sovereign EVM chain ID | `4643703110461398626` |
| Mock token | `0x0e802cbd7a6e19be094e977ffa719460c00d5c2c` |
| Mock runtime SHA-256 | `0902f0d56e92ea504a0e3b3e8eacdad67c260ec3b3227b66f24dac55f4bd818f` |
| Application governor | `0xffffffffffffffffffffff010000000000000008` |
| Governor public policy SHA-256 | `4865a5907b80fb9409b3c5ab65284afe698129f159234abce33a1592222b719a` |
| Native implementation | `598302b4f7b965f8a4efb46e7ffeb2928da7e932` |
| Frozen comparison file SHA-256 | `030878abeee9623be15d10be35ab57e1361e4648355460b48076d6fdd4ce2e2e` |
| Canonical proposal digest | `80f0c07aa849a81c72c432b78194572bb63a0f3be8fb025705225c0d3eda8442` |
| Proposed Solidity byte digest | `8cce6dc1135cc0784956401b70579246c74b61c3a68f425842c9225cfdc9406b` |

The [review proposal](proposal.json) inserts one constructor branch for this chain and requires this exact token address. The original mainnet, Sepolia and development-chain branches and the existing fallback remain byte-for-byte. The full native chain ID, genesis root, deployment block ID, state root and mock token readback digest are all in [the pinned scope](pins.json). The published proposal is unapproved.

### Independent review

Download [the public fixture and review package](constructor-staging-public.tar.gz) and check SHA-256 `2534159b3072e52d3f6a2b2c20c41c252d292da3ca506283538e5065ec416f45`. Authenticate the retained `public/head.json` from an independent custody channel before relying on replay. Its published comparison digest is `3e7fe1e53985ac42e9eb1c56700aec7d2681287fea06866b071df1a08f477345`.

Replay from a clean checkout of the native implementation with the pinned Prague, Wasm and witness dependencies, `eth-abi==5.2.0`, and compatible OpenSSL. The package contains only public evidence and reproduction code.

```sh
mkdir review
tar -C review -xzf constructor-staging-public.tar.gz
python3 review/qualify.py verify --source /path/to/exact-native-checkout --public review/public
```

Use the [offline auditor](../../../../qualification/application_portability/manager/README.md) with the exact release source and the four inputs in `review/review-inputs/`. A reviewer under separate administration must validate the exact bytes against an independently authenticated policy and provide a detached review approval. That approval controls export of isolated build input. Native governance, deployment and wallet authorization each retain their own authority.

After legitimate approval, require an exact byte diff before compilation, the unchanged release compiler settings, stable business-logic semantics, the expected constructor behavior, and proofs of the frozen success and refusal cases. Re-run the matched lifecycle with the existing CSPRNG-generated disposable fixture only if its local authorization and signing state remain available. A replacement fixture changes the preimage and requires a new exact review.

### Français

Le jeton sans valeur a été déployé et authentifié sur une chaîne V5 isolée. Le rejeu sans clé confirme la hauteur 6, le jeton, son offre nulle et la politique publique du gouverneur. La proposition ajoute une seule branche conditionnelle au constructeur d'origine. La compilation adaptée et le déploiement exigent des autorisations séparées.
