# Reconstruct the exact original OZ4.9.6 compiler input and output

These are public npm package source and compiler pins only. No original private
archive, signature records, keys or generated 13 MB compiler output are part
of this source package.

Prerequisites: Python 3.12+ and Node.js (the independently executed reference
used the available installed Node runtime). The two official npm tarballs are
integrity-pinned in the manifest. No npm package scripts, npm dependency
resolution, or external signing service is used. The component invokes only
the verified Emscripten soljson compiler; all source units are provided.

```sh
python -B research/capacity_omega/materialize_oz.py /tmp/oz-rebuilt
# or supply independently retained tarballs, verified against the exact pins:
python -B research/capacity_omega/materialize_oz.py /tmp/oz-rebuilt-offline \
  --oz-tarball /path/to/contracts-4.9.6.tgz \
  --solc-tarball /path/to/solc-0.8.24.tgz
```

Actual fresh reconstruction using official npm downloads independently passed:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| Standard input (187 exact source units) | 746759 | b00d18dfab36e8813368a18e3f4dbcab1b981d51c2005c56ce3d4102eeffd95a |
| Exact original output | 13671477 | 73862e61242e86b30e5c3833a2c1dee7a63b7fbd8537b9bc1b4da1e787807b66 |
| soljson.js | 8875313 | fb59b825b7d57f9de89cd9de2415b12aab1fcc7eb2573fd2bf5c9b969eacf4d9 |

Compiler identity: 0.8.24+commit.e11b9ed9.Emscripten.clang. The full input
retains optimizer 200 runs, Shanghai target, AST, ABI, complete creation and
deployed bytecode output, original source order and exact serialization.
Both original ERC777 compiled initial/runtime bytecodes and complete ABI hashes
match. The builder checks the complete input and output, not only the selected
contracts, and retains any mismatch under a distinct filename while refusing
to claim exact qualification.

The original ERC1820 raw envelope is separately reproduced in reference
Ethereum execution. The native ERC1820 compatibility predeployment is not
that raw envelope and does not establish universal Ethereum interoperability.
No real SOV, production activation or external transaction is inferred.

## Français

Le programme reconstruit les 187 unités sources exactes d’OpenZeppelin v4.9.6
et le compilateur solc 0.8.24 à partir de leurs archives npm publiques, dont les
empreintes sont inscrites dans le manifeste. La reconstruction indépendante
a retrouvé à l’identique l’intégralité de l’entrée et de la sortie d’origine.
Aucune archive privée ni sortie volumineuse du compilateur n’est publiée.

Les options hors ligne acceptent les mêmes archives préalablement conservées,
avec vérification intégrale de leurs empreintes. Tout écart est conservé sous
un nom distinct et ne vaut pas qualification. Cette preuve porte sur la
reconstruction du compilateur et non sur une activation financière ou
l’interopérabilité intégrale des enveloppes Ethereum.
