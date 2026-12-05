# Application deployment policy intake

The structural check compiles unmodified application sources to the Solidity abstract syntax tree and inventories direct chain-identity reads. It found four conditional `block.chainid` references in the released AGIJobManager constructor. OpenZeppelin 4.9.6 TimelockController, a different governance application built from its pinned dependency, had no direct chain-identity references across the 11 emitted source units. Both results come from exact unmodified source. [Executed readback](ast-readback.json)

Absence of a direct reference cannot demonstrate portability. A constructor may depend on other contracts, indirectly invoked code, network-specific storage or economic authority. Conditional references identify where independent review should inspect deployment policy before a chain-specific adaptation is considered. This scan never edits policy or authorizes an operation.

Use the release checkout, compiler and npm modules pinned by the [AGIJobManager benchmark](../agijobmanager_head_to_head/freeze.json).

```sh
python3 qualification/application_portability/inspect_constructor.py \
  --app "$manager_checkout" --compiler "$solc" --modules "$lab/deps/node_modules"
(cd qualification/application_portability && python3 -m unittest -v test_inspect_constructor)
```

**Français.** L'analyse relève les lectures directes de l'identifiant de chaîne dans l'arbre syntaxique compilé. Elle a repéré quatre conditions dans le constructeur d'AGIJobManager et aucune lecture directe dans les unités émises pour TimelockController. Cette vérification oriente la revue et ne démontre à elle seule aucune portabilité.
