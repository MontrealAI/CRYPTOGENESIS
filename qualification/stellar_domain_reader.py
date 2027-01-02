"""Recover the frozen two-domain campaign from independently selected public pins and no signing keys."""

from collections import Counter, deque
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from sqlite3 import connect
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.stellar_domain_campaign import FILES, FROZEN, next_phase, physical, reconcile, reference
from qualification.stellar_domain_escrow import (
    C,
    DEST,
    QUEUE_LIMIT,
    SOURCE,
    TRACE,
    Journal,
    audit_copy,
    check,
    pin,
    validate_authority,
    verify_decision,
    verify_epoch,
    verify_grant,
    verify_funding,
    verify_intent,
)
from qualification.stellar_domain_transport import Wire
from qualification.unified_network import StandardCrypto


# SHA-256 over canonical {path: sha256(blob)} for every producer dependency in FILES.
# Read directly from immutable Git trees, independently of the sample and its trace pin.
HISTORICAL_PRODUCER = "ae5d545bee21252937edf42cbe92ed00aa8cbf03"
# Historical tree 25d724418f567c8d04a40cc17127dcaacc446cb0.
HISTORICAL_FILES = "b61c69ef7fea75dc53bd20d1ce94cb1241827b0fc7cb18803a313eab64f9d2a4"
RESOURCE_PRODUCER_PROFILE = "51955c44ffe598218d033a3edcdb5bf95564f12b438d495669e0f7ce20886092"
TEMPORAL_PRODUCER_PROFILE = "33683ced571b6288d83dcfb79ec2dd203f19710118965e8adc3c6a7146078150"
TIMED_GOVERNANCE_PRODUCER_PROFILE = "5131ae55f805299fa6290144e5af06a1f2132386e5f88b8a35b792d8096ca658"
AUTHENTICATED_STORAGE_PRODUCER_PROFILE = "334f78ee7cd9bf74e2298e8b95e030f78fb303dc51c571ab9e3a63be888fc019"
# Successor fa59052194132d47290bc587a0adcbc917cdd053, tree 62742f0a92e91cc908da748f7f780e02de157e11.
# The receipt journey changes the initial 15 files and the 23-file wallet selector.
# The selector alone cannot approve replay. All 72 inputs are checked below.
RECEIPT_JOURNEY_PROFILE = "85007b9dcfd9b05b25061169a1e481bf7835935631515d01b1ebd7f030f7431e"
RECEIPT_WALLET_PROFILE = "bbfec8f197ad62cbf34f55a98d38f62a4362f12065980a1850af295b7bf4d3bd"
RECEIPT_REPLAY_CLOSURE = "2ef49a5b979f27f23dacb771a138ef13b46a85c1dab8caf4f44c318166e5c971"
# Observe both responses through the end of the read-only receipt lookup.
OBSERVED_RECEIPT_JOURNEY_PROFILE = "b23d6018eb32c062aba81b814bbceaeac4b4293182916081b46a77ae7e349cb7"
OBSERVED_RECEIPT_WALLET_PROFILE = "71f5502b04a4a27736a3d9c53cc3cc69f92352a7cf9de95864258a1d4264696a"
OBSERVED_RECEIPT_REPLAY_CLOSURE = "8fa163f028fdd73f18dd478e39ddb97a8d7190e1c9ca044c18450a271067d83f"
# The integration keeps both the chartered browser and expanded TEST code paths.
# Its selector requires the combined installed closure, never either parent's closure.
TRANSCENDENCE_DOMAIN_PROFILE = "f1b97b1cf373677d6a668eb3cb4f8328e8377984518c2871852e777996b3f9da"
TRANSCENDENCE_WALLET_PROFILE = "7b3b45e88d2718f456ec5003bb8a8cc98c6bed811e43915887f64f8642fc23b0"
TRANSCENDENCE_DOMAIN_CLOSURE = "65407d76a72fa4c21b670998b628a70e73d05508cee6eadbedc187010bbbd15a"
TRANSCENDENCE_DELIVERY_DOMAIN_PROFILE = "0e0241fd765a4ed1b977f034698374c7e73f3c2e21ecae1fdedca34f9070d2f7"
TRANSCENDENCE_DELIVERY_WALLET_PROFILE = "f8dfb92ccc4cb5abe336cc6f8cfa6adf719a1c5c6a066e8717d907350c2a2855"
TRANSCENDENCE_DELIVERY_DOMAIN_CLOSURE = "caee4f8cbd82b843b8542af7130524d49e57cfefcc8c3369bab9f57c4a763e46"
TRANSCENDENCE_CONTINUITY_DOMAIN_PROFILE = "066c25bc7530d6ac0ee819c8aa51769e60ea32d726a821f93229629670d713da"
TRANSCENDENCE_CONTINUITY_WALLET_PROFILE = "1b4782d10c5a9bfeff42c419c4f122b2e84a1cffd37ee7024418bc9825699e2a"
TRANSCENDENCE_CONTINUITY_DOMAIN_CLOSURE = "c827ab502b43b63edaa944197adac176e0401be1fe6436f8ca7808a2bf8ab3df"
TRANSCENDENCE_COMMITTEE_DOMAIN_PROFILE = "79a15b2a83509712099fd2dfa3c0730f2da2c26250ddc6286a0a30f7acf15bd2"
TRANSCENDENCE_COMMITTEE_WALLET_PROFILE = "8ef726e90f9c17b2684156882f79dab18ccc21d02e9d2abc5a95dbfdd341a569"
TRANSCENDENCE_COMMITTEE_DOMAIN_CLOSURE = "6d149da645bfd1b352ac6a4cb8f0548949be5c4f2e17a9405dc346937142a97d"
TRANSCENDENCE_MANAGED_DOMAIN_PROFILE = "c56960faf9f6645eaffa7a15d0eb5640604f0005daa1bc74a56974d8db34bf65"
TRANSCENDENCE_MANAGED_WALLET_PROFILE = "c80f3fa847466099e9d5b48f8e36a544136820168e07d2293b3ba6525fed727e"
TRANSCENDENCE_MANAGED_DOMAIN_CLOSURE = "3f0944e69771d0dd9ef8f8e7533ac1b93f2163742fc694375471320590b1eb2c"
TRANSCENDENCE_RUNTIME_DOMAIN_PROFILE = "8acf9e02c1d012ae585f9350261d8ea1bf759860ac9094e79c3c44a978bfc397"
TRANSCENDENCE_RUNTIME_WALLET_PROFILE = "91d6b852a7e3f962e0ccbb6ace4847a478ea62f661b8542c4ea7f0d8587843b0"
TRANSCENDENCE_RUNTIME_DOMAIN_CLOSURE = "f45722781679c5690f0e9685720ccd3a172b5a0d59e4684b1c2999dda1858c92"
TRANSCENDENCE_INTAKE_DOMAIN_PROFILE = "c8febf5d628a7489e788cfced97e5d4ff461481f139f2cfafc36b7a734082724"
TRANSCENDENCE_INTAKE_WALLET_PROFILE = "e37126360b2d7053b29f85fedf9b5fcf4f1fe4cd56a9adb9016ee92563ee38ea"
TRANSCENDENCE_INTAKE_DOMAIN_CLOSURE = "e26761a1e26fed0bcb7146d885bf2e8d5b2f9583584b23890f9b3d3c30fc7f70"
# The producer and intake selectors are unchanged. Only this distribution
# imports the new qualification module and requires the larger closure.
SUCCESSOR_DISTRIBUTION_SHA256 = "9ad3ed4bb1eb504582b2a1576b94a158aee2dde81cbe79d825574cbaaa851b05"
SUCCESSOR_QUALIFICATION_REPLAY_FILES = ("qualification/successor_qualification.py",)
SUCCESSOR_QUALIFICATION_DOMAIN_CLOSURE = "c9bf827c1bfc5a540e6b5e6ffff8a8a4544814cc6fed00c066a47949e4f94583"
SUCCESSOR_DUTY_DOMAIN_CLOSURE = "987856e0f6490067f00ec2841e30381903c870899ffee4147031763e8b17aee4"
RECONCILED_DISTRIBUTION_SHA256 = "ed01dfe0a6e4e6efe80e3cd2a5165038c5e48dac1bbad30b65cf9995fcbe3f67"
RECONCILED_DOMAIN_CLOSURE = "e52d5fede88357ba0a659b73aaebfac18cfe5e20a9e00f1d80a5c2cf9ec20996"
PREVIOUS_RECONCILED_DOMAIN_CLOSURE = "4e035b4d14d876c62f20ed06e5f32181d18974eac578ffdb4009fe131b5d3ada"
# Expanded TEST recovery reads retained JSON with the unchanged storage adapter.
# The selectors identify the reader family. Each version must match its full inventory.
EXPANDED_RECOVERY_DOMAIN_PROFILE = "c456786a829ffbd84f2c1a21fd31a42acc13b6630a5519ab1ee54cb7c7746836"
EXPANDED_RECOVERY_WALLET_PROFILE = "2e2c05d76498c9717cd8c3d28dfcdb88b90c7302da14eb43c097e3a450da958d"
EXPANDED_RECOVERY_DOMAIN_CLOSURE = "d09bf7c78e53c51190a26486894f9bbdfd468b45053934cc5fb4c906e00a2c23"
SUCCESSOR_RECEIPT_DOMAIN_CLOSURE = "3ed559fd76b0d35ca9f2ae44ac569343dfba60e80f687c8be70f77b0799fab2b"
COALESCED_DISCOVERY_DOMAIN_CLOSURE = "9a0d97eef93cc52db0f2e8f0dd9b44a3f2d8ce732794592bda5d13e6ee40aefc"
CERTIFIED_RECOVERY_DOMAIN_CLOSURE = "5febee6210c3a68aabd0bb0f12004b55794f7cbf481faaaa15dafffe2fb97749"
PROOF_INVENTORY_DOMAIN_CLOSURE = "8d86376fe62fb4c92afd06d4f615171f2d576b7432ada404a5631c3dbb44fa56"
ADDRESS_RETRY_DOMAIN_PROFILE = "651252d2b0a86045bba5397c29d4bd33c3f9dcd54bfe9b71d2d5116483196035"
ADDRESS_RETRY_WALLET_PROFILE = "4160eebfeca5e07a2cb8a8e1692a02a476215f9919282a36963bb06f8c59c4ce"
ADDRESS_RETRY_DOMAIN_CLOSURE = "a2c8cba7f276e68226c1cfa484f68080e7df351884b3b1dd8dc691b710a3e69f"
SUCCESSOR_ROSTER_REPLAY_FILES = ("qualification/testnet_release_roster.py",)
SUCCESSOR_ROSTER_DOMAIN_CLOSURE = "25684a822962d1cf6d368485f4b25e12f608c7c280f4915aff4b0e3de7c476a2"
# v3.3.3: retain the full 100-file inventory; bind the changed release modules.
V333_DOMAIN_CLOSURE = "6bd13f5ceafa1068d86f1a3b4ebd59724ea5d93ffbb00186fee96cfce80b9058"
# Exact overview retry implementation and its deterministic wallet journey.
OVERVIEW_RETRY_DOMAIN_PROFILE = "88a00d90552d19d8846bceaabfc34be78c928be14f65a765faaababc2829fd13"
OVERVIEW_RETRY_WALLET_PROFILE = "1e9fd6aa8a2e22d6f4933fd1f3ebd320e327db5aef7cdf1a22b0827b5f60b050"
V333_OVERVIEW_DOMAIN_CLOSURE = "48f365bb201b5d00f11d79aad15663bbfdc40f69cc34f6d7e23022b99ac33151"
SUCCESSION_REPLAY_FILES = (
    "cryptogenesis/upgrade_review.py", "cryptogenesis/evolution_constitution.py",
    "cryptogenesis/evolution_transitions.py", "cryptogenesis/finality_construction.py", "sovereign_compute/wasm_memory.py",
)
SUCCESSION_DOMAIN_PROFILE = "60f0c712af9012f3c8285488fd04befd5fe11a9eab7285faea58a4840e55ca5a"
SUCCESSION_WALLET_PROFILE = "9511b15a0230be02d1c440b96bb42cd50e77fa0c279ca0a30457641f4ffe69e3"
SUCCESSION_DOMAIN_CLOSURE = "dbbdf7e741110669e59769ce7ad3aad27d47e741e8e7687063bf60771ecbf53b"
# The paired desktop/mobile qualification orders reads differently. Enroll the complete inventory.
ATOMIC_REPLAY_FILES = ("cryptogenesis/atomic_continuity.py",)
ATOMIC_DOMAIN_PROFILE = "14a1fd9ca254462aacaaf7b58f4a1c1489fc669e86268d87d9c9ef88b13f783a"
ATOMIC_WALLET_PROFILE = "cdbcbe99596401a123f573332009f360af5398de581640546838bed4f36c282d"
ATOMIC_DOMAIN_CLOSURE = "0c0083e7c54345fc8d2e8c6ea9dec3e714d20f55a8ea8dc60a308e4463b98b1e"
# PR 190 retains the same historical producer and checks the #189 merge lineage.
WALLET_REPAIR_DOMAIN_CLOSURE = "07ff1c4ac68ddc2f65abd1ab93fe0bfd53a3b8c86da92861b10b5ecd7541170a"
PAIRED_DOMAIN_PROFILE = "d305b401956dfb6c1c5a943e6a81771362af5462accd85e7675b308e299d8647"
PAIRED_WALLET_PROFILE = "d9b1a0be666a4df02915eaee499dcf377933da3f51669f2dd5d8417dc9a477a0"
PAIRED_DOMAIN_CLOSURE = "1e9cc3fb65507ac8fe3984c0ac8f853ffeeb403a56abf66e1d528cf59505bc3d"
CHARTER_TEST_DOMAIN_PROFILE = "abfa2f0bfa05252ca0bec363500bdbb7f84bd9566deaa0b80733ffc005c459d4"
CHARTER_TEST_WALLET_PROFILE = "77dc42d4bfeb434677912b756c1252239f3253672ee1baeb7b89c4c77a0a5e11"
CHARTER_TEST_DOMAIN_CLOSURE = "93d53b8ba25d5087869bd1bb71d2c0e66b42e967fcac09b80466a5bd1ff4d8f8"
PANEL_TEST_DOMAIN_PROFILE = "ae42690cb7d919f4668e2de64482f597b475850e7f9cdc929660f1a4cd6351e9"
PANEL_TEST_WALLET_PROFILE = "127e51be953a120fa28de3934239fd9af30a516296a6fbeda12df73e7f3b567f"
ROSTER_TEST_DOMAIN_CLOSURE = "b149d4e9d540cab04fcb21142c3b9c86c247671e125b44846d3d95079727fcce"
PANEL_TEST_DOMAIN_CLOSURE = "e100c2ed3a23e112276051dafa7bdecd1b8f8b735dea0661f576711ff051e3e3"
SPAN_TEST_DOMAIN_CLOSURE = "a2842b97decb7c3312ba1817ec7557b6da69c4c362ffeeb290d67912bcda894a"
MACHINE_READER_FILES = (
    "cryptogenesis/continuity_machine.py",
    "sovereign_compute/isolated_vm.py",
    "sovereign_compute/runtime.py",
    "sovereign_compute/vm_worker.py",
)
MACHINE_TEST_DOMAIN_CLOSURE = "0d9c193d29a9b93b519d52e657c7a9e320fcb15029dbdcf6718aad6c4374ab7f"
PROCEDURE_TEST_DOMAIN_CLOSURE = "98c68a5dd1cb927ed6f23eebb86e686af26379051f51407d94a8c19b2032329c"
# Exact opening-review reader. Only the complete interpreter inventory is eligible.
OPENING_DOMAIN_PROFILE = "2244799af9c06a486058d0371e0c6535520b8d5252ec0dc59fb6f8af62ff1fc7"
OPENING_WALLET_PROFILE = "48641aa04978adc66680ec9c0ddf141b363fe55200d347abc0c8eae6c1485ada"
CANDIDATE_DOMAIN_CLOSURE = "6ae72b3cf127dcfacc85cf4c697ed224dd56e8cc8bf5b8ee98d4d80d136e63b0"
MIXED_DOMAIN_CLOSURE = "9111d083f00fdc3f169de0fccc58cba2dc88bcc893cbb7277a970b058ad421c8"
STEWARDSHIP_DOMAIN_CLOSURE = "a26c638d98a7a307c3df6da5bbb4f5ca20e36e6f33037dcc369fd49c7006144c"
COMPLETE_DOMAIN_CLOSURE = "8d9dc75012b8a2923107f383d9b0ae4ef8e64b873e73e72e4ff6f32956ab40ee"
RETAINED_DOMAIN_CLOSURE = "16192c7a949fb2d76eaec59d7a50b668c1d6ef8c09d7c3bafd2ed7a4a9bc1394"
SERIAL_DOMAIN_CLOSURE = "60e93957b3b5647f03a3a336f224fc7af19616d9a2ab57bc402513593e865bbf"
HANDOFF_DOMAIN_CLOSURE = "5152c7dc4ffc46d43570d3be41df1e779d174f034e53db6c5716a449e0d11875"
OPENING_DOMAIN_CLOSURE = "755df180ebb9a839a2ff7f0cae9adf25d9d658b96ac4741076e2e4269330cab9"
# Reviewed TEST successor e070a560. Require the entire predecessor inventory
# plus the exact two workers, adapter and dependency locks for fork replay.
FORK_DOMAIN_PROFILE = "c482221c1e506d14f93b9d229aac09a48f4faa7bb05f602594f5269138da4aea"
FORK_WALLET_PROFILE = "6fb09810549366d98665e8547bc96ae8cbdb29fb2fb00fe3067f45bba76945c2"
FORK_DOMAIN_CLOSURE = "92e5122bdf74b8489d715e1606411ff3a54faa2f87c3a4b4d97321403669f103"
# #465 wallet-only presentation revision 0498dd63399743adc8dad5596ae44c56f32ee97f.
# Retain all prior closures and the archived producer's immutable inventory.
FORK_WALLET_REVIEW_DOMAIN_CLOSURE = "741425bf9e41dd0383808606ce1c02436dc005cb28d54b98ad0ea3770c85b73b"
# #465 v6 candidate a93b29922301099f4ffc07eec8412dd1275f0281,
# tree 5118df1c790f49e74b2495688799f287bcc21aa0. The complete 126-file
# closure admits the exact reviewed reader, including the charged-fee path
# and all v6 execution, policy, intent and isolated-worker inputs.
V6_DOMAIN_PROFILE = "4c16a7008b93764dd6de218ceef6dec7fcf2302ee9768c4ca2d778aeb932bd1f"
V6_WALLET_PROFILE = "28ae47442774ba8adc9b20a89230484e4ea2840f54d6d5c0fc3f8df5d9dd689d"
V6_DOMAIN_CLOSURE = "429c7eba6644bd352a64da510a0a66343ce6d4a32ad870664adbb746db44b42d"
V6_REPLAY_FILES = (
    "cryptogenesis/certified_fees.py",
    "sovereign_compute/capacity_policy_v6.py",
    "sovereign_compute/capacity_v6_execution.py",
    "sovereign_compute/capacity_v6_intent.py",
    "sovereign_compute/capacity_v6_worker.py",
)
# V7 candidate b32ce178041e9470d4f3449518acfea2fc9de0e5,
# tree e48b6a4b80f9579e30d8b988b3f3aae21a5fc81c. Admit only the complete
# 127-file reviewed closure, including receipt-indexed renewal history.
V7_DOMAIN_PROFILE = "334179df30d7cca354310002ea2637fecfe44cc44c9b4e0f48dc9d6ac1f79edd"
V7_WALLET_PROFILE = "4a9dc0c9927cb24c0a6bc3f18ceed9e11664dcdf126297c491e6ce21300f0122"
V7_DOMAIN_CLOSURE = "7a81bf51d2768f8e248f2a0b9d1e195b5e816528619482465fc9caa5e73889a4"
V7_REPLAY_FILES = ("sovereign_compute/capacity_v7_renewal.py",)
# Combined reviewed TEST source ccaa0adb8ca5d40050af13ebc69a16a5f92a074b,
# tree 2d7a2b426e684434ed3f2e9af8c86a3d30909faf; exact 134-member closure.
# Prior profiles and historical producer remain immutable. Optional open TEST
# enrollment source is bound, not asserted to execute on historical replay.
COMBINED_DOMAIN_PROFILE = "5bd099b4550bdb944e8a01c3d9dc19a947ac7cb885793272a38784671166a653"
COMBINED_WALLET_PROFILE = "2cc44f15a022e48f016973b374978c6bec54423a6a631c5ed1070a3735c1f5b8"
COMBINED_DOMAIN_CLOSURE = "974b84d478f187555fe168e575c9c8db9004fd43f4835649c802bdc12d915eca"
# Exact finite decision scan successor; only distributed_peer.py changed,
# SHA-256 deed4cdeee4e1e843b30cdc7f77a51d81b81cf0e1324533823ed87da4e775b56.
FINITE_DECISION_DOMAIN_CLOSURE = "ac2f542b8f13497d8cfc79118f2fd695e117d3c31b1aec2389357f79fefad925"
# Exact wallet/RPC preview successor 94ed003183e397e70b427d92d77ca7b741020f13,
# tree 57847e8ec9209c80f8a5065050ef835edea89a6b. Earlier combined
# closure pins remain immutable; the previously implicit RPC import is
# independently bound for exact earlier and successor combined readers.
CAPACITY_WALLET_RPC_DOMAIN_CLOSURE = "00ca3e16c36e89ef5ac43671bc7e0516220398c0ad6258ba1a01dfc3cc5ea94a"
CAPACITY_WALLET_RPC_SOURCE = "sovereign_compute/prague_rpc.py"
PRIOR_CAPACITY_WALLET_RPC_SHA256 = "20d2730df7c58966dbbd69860e511a31b5a234f70fbc418717279908d29b0731"
COMBINED_REPLAY_FILES = (
    "cryptogenesis/_winfile.py",
    "cryptogenesis/enrollment_gateway.py",
    "cryptogenesis/necessity_decay_policy.py",
    "cryptogenesis/potential_research.py",
    "cryptogenesis/wallet_enrollment.py",
    "cryptogenesis/wallet_storage.py",
    "sovereign_compute/erc1820_predeploy.py",
)
FORK_REPLAY_FILES = (
    "sovereign_compute/forks.py", "sovereign_compute/fork_worker.py",
    "sovereign_compute/fork-requirements.txt", "sovereign_compute/ethereum_intent.py",
    "sovereign_compute/prague.py", "sovereign_compute/prague_worker.py",
    "sovereign_compute/evm_worker.py", "sovereign_compute/prague-requirements.txt",
)
REPLAY_FILE_PROFILES = {
    COMBINED_DOMAIN_PROFILE,
    V7_DOMAIN_PROFILE,
    V6_DOMAIN_PROFILE,
    FORK_DOMAIN_PROFILE,
    OPENING_DOMAIN_PROFILE,
    PANEL_TEST_DOMAIN_PROFILE,
    CHARTER_TEST_DOMAIN_PROFILE,
    ATOMIC_DOMAIN_PROFILE,
    PAIRED_DOMAIN_PROFILE,
    SUCCESSION_DOMAIN_PROFILE,
    OVERVIEW_RETRY_DOMAIN_PROFILE,
    ADDRESS_RETRY_DOMAIN_PROFILE,
    EXPANDED_RECOVERY_DOMAIN_PROFILE,
    TRANSCENDENCE_DOMAIN_PROFILE,
    TRANSCENDENCE_DELIVERY_DOMAIN_PROFILE,
    TRANSCENDENCE_CONTINUITY_DOMAIN_PROFILE,
    TRANSCENDENCE_COMMITTEE_DOMAIN_PROFILE,
    TRANSCENDENCE_MANAGED_DOMAIN_PROFILE,
    TRANSCENDENCE_RUNTIME_DOMAIN_PROFILE,
    TRANSCENDENCE_INTAKE_DOMAIN_PROFILE,
    "33c4212a3df9a9afd36b89d31c9d6af5aac0be05f3a7205e514c10755d3a47be",  # Federation custody readback
    "e646bd87f4fec67b93f133475a6f53ac2718ba377dbb21caf04452cf4662d9be",  # Fixed native TEST federation
    "f4b5ee1953cca1e5d56c8d383631f2a0738445084e50797bb7879bd8dd9418ac",  # Expanded TEST roster reader
    "cf6b927de66ffdc5fff6914e869e1c2c73c8e3680468294c04704b0e1b381d71",  # Component TEST roster reader
    HISTORICAL_FILES,
    RECEIPT_JOURNEY_PROFILE,
    OBSERVED_RECEIPT_JOURNEY_PROFILE,
    "ff7b99de4eca9a84a473f16d981aef43b21ce18a2c1a3230c48b17d0ec6cb7ec",
    RESOURCE_PRODUCER_PROFILE,
    TEMPORAL_PRODUCER_PROFILE,
    TIMED_GOVERNANCE_PRODUCER_PROFILE,
    AUTHENTICATED_STORAGE_PRODUCER_PROFILE,
    "ba4e2b1a01a9b1ac5f077086e3e1a4410b5c90570dc894039250a3ef9e425465",  # TEST compensation evolution
    "a75706d9273ad9f884ee4bb456b3143afbb5cc0d7efc7f7e1c1395e69a7015b2",  # Checked proposal reuse
    "b2fc3dc21c4516e55627c01b5b87df258542b351db361f273bfdb35060d14209",  # Backup and QR wallet journey
    "116dbb5407775633b18368d605aec82bbc075bf3e7a97fb375ac13258453833a",  # Desktop wallet provider selection
    "0654bb76997a2564a01669eac3f2ea50c795a3be3f322e90e99abc25ba6d8876",  # Opt-in TEST validator expansion
    "3a0774b193aba9a572f7a01338e353904152d7416b6b119829709a5db6200d7c",  # Certified founding boundary
    "e58095bd33d23e5e03ff420690b96ba6698863fbbfda2262f6e15fcf387ca8b5",  # Permanent Founder Authority
    "ece89c802fda2638de125265770355a704449ac611faf68970dde6d7f2dcb7ce",  # Independent checkpoint witnesses
    "c08b3153f0e0d086efdde8b99f67de5d7c3fbd87cd991c2a8a03be2be2388ecb",  # Constitutional reserve mandates
    "c46963aea434939036bbec8e60bd795845ce34634020b6787e864c4afb46fc2f",  # Chartered Founder continuity
    "fab15ab445bdb3d6a2eb69c3f9ce44c4f56d10692f1374c9e0b944edc6dbd8f9",  # Certified operational handoff
    "2ff906c820595d8a89f191bb13851ca44aeea5a724323f49763179b498213395",  # Continuity with certified operational handoff
    "e42cc8c8df0abb7ebefc134bae28d993ccafa1b7d2f5dd3bfe584624c0273118",  # Wallet qualification fixture lifetime
    "ce75097c5a0b57fe0ef3c5177d627b236362eef3f4f6d9c946f47b0ce3d05496",  # Operational handoff with wallet qualification repair
    "6b5a038e6e5bdb20264d8cde2deb9068e916fc5bd638a15e049dbc26526faa4a",  # Chartered separation of allocations and payout accounts
}
# The archived producer's statement stays at its original 15 files. These eight additional
# files are executing reader, wallet and Jobs paths independently reviewed on the three trees.
READER_EXTRA_FILES = (
    "cryptogenesis/state_pages.py",
    "cryptogenesis/state_proof.py",
    "cryptogenesis/wallet_app.py",
    "cryptogenesis/wallet_sdk.py",
    "sovereign_compute/native.py",
    "sovereign_compute/native_cli.py",
    "sovereign_compute/native_jobs.py",
    "sovereign_compute/native_sdk.py",
)
WALLET_REPLAY_PROFILES = {
    "4822cc3ad185c81898bf69a6881e5c92491f93d5daf9de4d78a62c1f8037f13c",  # ae5d545
    "d330307d679246ae694fd8a28436f61b3ff204e30356a3ec80a1ff4295b41910",  # fa59052
    "71e73afc74a0d77458f8653d3417bf9b785178bbe0c33005f2b89e14d677d914",  # fe807b6, SDK from d12f9ff
    "521d0d8259df2fa2b38b13cb8075c7df1024dcc7c466aa47a8af0872f0d11fff",  # 028a1b9, opt-in terminal Jobs
}
# The resource reader adds an execution route. Bind its exact transitive code
# for this enrollment while retaining all earlier producer and wallet digests.
RESOURCE_WALLET_PROFILE = "15947044b126b4728945a8b88e0a126c8821611b8b543ee6915c817df15a77be"
RESOURCE_REPLAY_PROFILE = "9edfe7d003f4e3b31c2d5cb5fd65daa167b3afa2e620aeb7cb9769b009aa52fd"
RESOURCE_REPLAY_EXTRA_FILES = (
    "cryptogenesis/evolution_registry.py",
    "sovereign_compute/evm_review.py",
    "sovereign_compute/prague_client.py",
    "sovereign_compute/prague_resource_execution.py",
    "sovereign_compute/prague_resource_worker.py",
    "sovereign_compute/prague_resources.py",
)
TEMPORAL_WALLET_PROFILE = "7739b2d7222d51732465b4f15198773087156c76f48da4c29cde3d18afdb8ed8"
TIMED_GOVERNANCE_WALLET_PROFILE = "be9e2c98cc4818dc7863c44b27477860aa3cf5e1eef7e21489841728e0dfc763"
TEMPORAL_REPLAY_PROFILE = "1827a66dc39c889aecbadee3e99683c379c9747a9fbc0545dac19848692b5f72"
TEMPORAL_REPLAY_EXTRA_FILES = (
    "cryptogenesis/certified_time.py",
    "cryptogenesis/evolution_archive.py",
    "cryptogenesis/node.py",
    "qualification/direct_round.py",
    "qualification/distributed_peer.py",
    "qualification/live_admission.py",
    "sovereign_compute/prague_temporal_execution.py",
    "sovereign_compute/prague_temporal_intent.py",
    "sovereign_compute/prague_temporal_worker.py",
)
# Bind the exact extra proposer in both readers that use restored direct transport.
DIRECT_TIMED_REPLAY_PROFILES = {
    "2d34ed86bb32a4e3be53bff063cba83eab8909b29523e7fbddc2d27a14002f68":
    "7151b260a7381a0a326563515e2c7625ec25d87847e4b0f48f794f47874e5331",
    "4266b32b3c338ad7d37dc610893bcb8bfd33646d51c20e5272be5efb85e009d2":
    "e0d63721cefb01d7360bcedbdc438cd612c2c56e1eae0b4c028bbe1e2a5b7fbb",
}
DIRECT_TIMED_REPLAY_EXTRA_FILES = ("qualification/direct_timed_round.py",)

# Authenticated storage adds a separate reader closure. Its admission leaves
# the historical producer inventory and older replay closures intact.
AUTHENTICATED_STORAGE_REPLAY_PROFILES = {
    "b8b8fe0c25fc3b667c6a9449397e9bcb7abd268de3b1fd13a8361650719aa25c": {
        "6a92ccc81af7f1c1e25b12f04f38fa43436cc5f3119577f48abee70e06b929a2",
    },
    "4658bcbfe42f0793b4e0a0075660adff5b3aca19660c3a12e718dcd2d823764a": {
        "00e7dd84b3ddbc51dcdb28861a3a54347a6b304fce7487f2901f2ba75c313ed6",  # bcf10a3, certified-time wallet preview
        "7045d171338ba72e135c831704cc4696da65efeec9e8d84085eb9123442b189c",  # Bounded public node state
    },
    "2d5c9fec59a8b3c9bdfb55b6f0456ac4b2ea1c14094e747e9b06784c86ffb027": {
        "cc247159d11be03fe2f590b6aa34f0b37a21e68a9812a9c8757df8f4a0860b4d",  # Wallet preview at clock activation
    },
    "a13b849ed8dbfa69724bf8184dd140995244dbd0b93752dda0c01fa1694c5b4c": {
        "30bbc7df6607707b615330d15c734721e8ca7c2c419ac27fc5874067a44341e7",  # Temporal live admission at activation
        "66aa81c25cc07e7b49c62a523a6c55e664a7af58fa7ffb211a6deaf2c0988599",  # Archived Prague V2 and V3 verification
    },
    "6581367cc5e2a6df0639670abb3c99201754899d663ebb0b4fac34c374b17d71": {
        "347d1109f5c95af91c85dfdd5564ebae4c9827db6678068fb63d083106491644",  # Certified-time wallet assembly and outbox
    },
}
AUTHENTICATED_STORAGE_REPLAY_EXTRA_FILES = (
    "cryptogenesis/evm_storage.py",
    "cryptogenesis/evm_storage_tree.py",
    "sovereign_compute/prague_state_execution.py",
    "sovereign_compute/prague_state_intent.py",
    "sovereign_compute/prague_state_worker.py",
)
WALLET_HANDOFF_CODEC = "sovereign_compute/wallet_ethereum_codec.py"
WALLET_HANDOFF_BASE = "ec9b374494ed49a1ff9d50a8bb65c951c37afda5b21909da1a9c40a2b0d78592"
WALLET_HANDOFF_CLOSURES = {
    "854c631247681040cd0677a07a12f9cd1298a78c074c1ec9dac5458a79c5ea75",
    "383765057887112abc4356a79d7dbfdd02e81f53d969a31a68f34c473ecbc0b8",  # Live signer configuration handoff
}
# The opt-in compensation implementation is a transitive dependency of the ledger and Jobs reader.
# The closure comes from integration e9eff5275a3dfe05a21acd9d16eb9287e556a5a5.
COMPENSATION_WALLET_PROFILE = "245eeea243fe7809fce8dc0d465035ed2e78c54452e036a0df377a26db08babb"
COMPENSATION_REPLAY_CLOSURE = "59f64f918647af4b1d4bb01345e575cf8cd6f1ec2dbdc37bc58766fd97dfa4ae"
COMPENSATION_SOURCE = "cryptogenesis/validator_compensation.py"
# Exact wallet-payment successor of the PR #105 installed reader. Existing
# profiles remain valid; the new path binds its additional executing files.
PAYMENT_WALLET_PROFILE = "7d2a8ff6b654288bbc904e0547e5cb18ae9a292988764314b4e46468701263af"
PAYMENT_WALLET_CLOSURE = "29b1b469b802c8979921a5e835796bac527b46ff006b50a03fc797726b3a354c"
PAYMENT_WALLET_EXTRA_FILES = (
    "cryptogenesis/wallet_evm_address.py",
    "cryptogenesis/native_accounts.py",
    "sovereign_compute/evm.py",
    "cryptogenesis/wallet_web/index.html",
    "cryptogenesis/wallet_web/wallet.js",
)
DESKTOP_WALLET_PROFILE = "a45510c7e256193ee870efdb344102818e6746c3ab29b5dead5b989f2bc20029"
DESKTOP_WALLET_CLOSURE = "eb519e8a25d44d70217c6fb754de63301357bfef89302e47a1dd84278f0a9fa4"
DESKTOP_WALLET_EXTRA_FILES = (
    "cryptogenesis/_evp.py",
    "cryptogenesis/wallet_update.py",
    "cryptogenesis/wallet_web/wallet.css",
)
WIDE_WALLET_PROFILE = "4401b4bc580941a7adcff5f5028200e64878804194dc2444d80d5c09ac07ce07"
WIDE_WALLET_CLOSURE = "d2a2b44cb9194e1fafd8690b91254417f6406ebc3709e4e4fc82b4c6c11ead8c"
FOUNDER_AUTHORITY_WALLET_PROFILE = "1e398292fe52791b8a1b266c6b16c6f8e71da42a3ba159cd77fb16279d7c6207"
FOUNDER_WITNESS_WALLET_PROFILE = "5a6bc22ee595c0c08ecbb6fed278ab43ef705d834889570f719cf9247557d6fe"
FOUNDER_RESERVE_WALLET_PROFILE = "746d87c0a6e2922292ce74dac2cfaf06437e0970455df087d6ffc1e0af1f82ef"
DYNASTY_WALLET_PROFILE = "f7967ba2a77e2f261858fa5e60525c5afd22eacee10701ef73ef78b6aab2770f"
DYNASTY_HANDOFF_WALLET_PROFILE = "d96903f83796664612f3040c26d2d19c79b6d55fe56a37d7bc60b206d626d70f"
FOUNDER_DEPLOYMENT_WALLET_PROFILE = "a4d5b51c726eecdc84c4585b9b13105d7f62d58a0a014b024aaf3e63b6a4ffad"
WALLET_JOURNEY_LIFETIME_PROFILE = "50cfc81fae3e5e27a090049c7903752ef7a5c36badd31141d7169a12a077159a"
DYNASTY_HANDOFF_WALLET_JOURNEY_PROFILE = "e52f8bd83529ca8d2cdabdc5815abb2d9bbd14ca1aec48a9d332e32876e395bd"
DYNASTY_SEPARATE_PAYOUT_PROFILE = "d671ced3e966645105eb1d76c76973740a8036fd2f37e783a06adf6acd91e1c0"
EXPANDED_TEST_WALLET_PROFILE = "47f59cf0cb9e8674b83fb58116e56c9cf5ffa3a5c42c783fa16ce64f94d6b8dd"
COMPONENT_TEST_WALLET_PROFILE = "a77728c4e2e7879e365b06ae6f6479c5cf361390f69e0024a9604575a85386b1"
FEDERATION_TEST_WALLET_PROFILE = "b8e809f50184774471736cf5905f554c1fd7ebf82c4b7dc911cd5388405e8f69"
FEDERATION_CUSTODY_WALLET_PROFILE = "6220c14e39ad033385fe2a0b9c004f77a2a1dee261d88a5058623dd568d073ef"
FEDERATION_WALLET_PROFILES = (FEDERATION_TEST_WALLET_PROFILE, FEDERATION_CUSTODY_WALLET_PROFILE)
WIDE_WALLET_REPLAY_PROFILES = {
    FORK_WALLET_PROFILE: {FORK_DOMAIN_CLOSURE, FORK_WALLET_REVIEW_DOMAIN_CLOSURE},
    V6_WALLET_PROFILE: {V6_DOMAIN_CLOSURE},
    V7_WALLET_PROFILE: {V7_DOMAIN_CLOSURE},
    COMBINED_WALLET_PROFILE: {COMBINED_DOMAIN_CLOSURE, FINITE_DECISION_DOMAIN_CLOSURE},
    OPENING_WALLET_PROFILE: {OPENING_DOMAIN_CLOSURE, CANDIDATE_DOMAIN_CLOSURE, HANDOFF_DOMAIN_CLOSURE, SERIAL_DOMAIN_CLOSURE, RETAINED_DOMAIN_CLOSURE, COMPLETE_DOMAIN_CLOSURE, STEWARDSHIP_DOMAIN_CLOSURE, MIXED_DOMAIN_CLOSURE},
    PANEL_TEST_WALLET_PROFILE: {PANEL_TEST_DOMAIN_CLOSURE, SPAN_TEST_DOMAIN_CLOSURE, ROSTER_TEST_DOMAIN_CLOSURE},
    CHARTER_TEST_WALLET_PROFILE: {CHARTER_TEST_DOMAIN_CLOSURE},
    SUCCESSION_WALLET_PROFILE: {SUCCESSION_DOMAIN_CLOSURE},
    ATOMIC_WALLET_PROFILE: {ATOMIC_DOMAIN_CLOSURE, WALLET_REPAIR_DOMAIN_CLOSURE},
    PAIRED_WALLET_PROFILE: {PAIRED_DOMAIN_CLOSURE},
    EXPANDED_RECOVERY_WALLET_PROFILE: {
        EXPANDED_RECOVERY_DOMAIN_CLOSURE, SUCCESSOR_RECEIPT_DOMAIN_CLOSURE, COALESCED_DISCOVERY_DOMAIN_CLOSURE,
        CERTIFIED_RECOVERY_DOMAIN_CLOSURE,
        PROOF_INVENTORY_DOMAIN_CLOSURE,
    },
    ADDRESS_RETRY_WALLET_PROFILE: {ADDRESS_RETRY_DOMAIN_CLOSURE},
    OVERVIEW_RETRY_WALLET_PROFILE: set(),
    TRANSCENDENCE_WALLET_PROFILE: {TRANSCENDENCE_DOMAIN_CLOSURE},
    TRANSCENDENCE_DELIVERY_WALLET_PROFILE: {TRANSCENDENCE_DELIVERY_DOMAIN_CLOSURE},
    TRANSCENDENCE_CONTINUITY_WALLET_PROFILE: {TRANSCENDENCE_CONTINUITY_DOMAIN_CLOSURE},
    TRANSCENDENCE_COMMITTEE_WALLET_PROFILE: {TRANSCENDENCE_COMMITTEE_DOMAIN_CLOSURE},
    TRANSCENDENCE_MANAGED_WALLET_PROFILE: {TRANSCENDENCE_MANAGED_DOMAIN_CLOSURE},
    TRANSCENDENCE_RUNTIME_WALLET_PROFILE: {TRANSCENDENCE_RUNTIME_DOMAIN_CLOSURE},
    TRANSCENDENCE_INTAKE_WALLET_PROFILE: {TRANSCENDENCE_INTAKE_DOMAIN_CLOSURE},
    RECEIPT_WALLET_PROFILE: {RECEIPT_REPLAY_CLOSURE},
    OBSERVED_RECEIPT_WALLET_PROFILE: {
        OBSERVED_RECEIPT_REPLAY_CLOSURE,
        "14d211aff162dbe1b94d2761dc547711bb8cd29c11ec64785a5c530f7f38694b",  # Retained release readback
    },
    FOUNDER_AUTHORITY_WALLET_PROFILE: set(),
    FOUNDER_WITNESS_WALLET_PROFILE: set(),
    FOUNDER_RESERVE_WALLET_PROFILE: set(),
    DYNASTY_WALLET_PROFILE: set(),
    DYNASTY_HANDOFF_WALLET_PROFILE: set(),
    FOUNDER_DEPLOYMENT_WALLET_PROFILE: set(),
    WALLET_JOURNEY_LIFETIME_PROFILE: set(),
    DYNASTY_HANDOFF_WALLET_JOURNEY_PROFILE: set(),
    DYNASTY_SEPARATE_PAYOUT_PROFILE: set(),
    EXPANDED_TEST_WALLET_PROFILE: set(),
    COMPONENT_TEST_WALLET_PROFILE: set(),
    FEDERATION_TEST_WALLET_PROFILE: set(),
    FEDERATION_CUSTODY_WALLET_PROFILE: set(),
    WIDE_WALLET_PROFILE: {
        WIDE_WALLET_CLOSURE,
        "60275e5dcdc74c24bf66d78d94b2bc4c0f1a337b8b9750bc387eb8f188e7cb05",  # Independent mirror route
    },
    "e971c9f3ac8de01d12877f0d24cac796474aee981e528158fbcdb6dc51d3bf78": {
        "d7917b3acac163bc452e2ba38c3e2ae6cb2ee8ed438c23fb68c919bc80bcfd01",  # Verified accounting view
        "94449af0ca5eb9e78bcdf079a0eaaa2c2973e230d800b0a1abb32567b4b7ef79",  # With independent mirrors
        "9c93a6366da52b36d401be80a92f9ffed8bcc5a5715d2a7fc75aa935d208da97",  # Integrated wallet and first-install verifier
    },
    "17f98e107805bcbc4ecd6a4264dfd3f98b6b882aee3e0e8773e273d05fa2a377": {
        "c7438bc6173d874f5d73fae8a98d065db5f128c8740f41c1d96bf5ded68b2cec",  # TEST validator expansion
    },
    # This integrated profile additionally requires the browser submission source.
    "de0b626fab10e1b9d7b0b5d9f04342d5e6cb6c2cee004a0fb770f6f74386f1f5": set(),
}
WIDE_WALLET_EXTRA_FILES = (
    "cryptogenesis/economic_amount.py",
    "sovereign_compute/wide_economy.py",
    "sovereign_compute/proof_bundle.py",
)
FOUNDER_AUTHORITY_REPLAY_EXTRA_FILES = (
    "cryptogenesis/founder_authority.py",
    "cryptogenesis/sov_constitution.py",
    "cryptogenesis/financial_gate.py",
    "cryptogenesis/custody.py",
)
FOUNDER_WITNESS_REPLAY_EXTRA_FILES = FOUNDER_AUTHORITY_REPLAY_EXTRA_FILES + ("cryptogenesis/history.py",)
FOUNDER_RESERVE_REPLAY_EXTRA_FILES = FOUNDER_WITNESS_REPLAY_EXTRA_FILES + ("cryptogenesis/reserve_mandates.py",)
DYNASTY_REPLAY_EXTRA_FILES = FOUNDER_RESERVE_REPLAY_EXTRA_FILES + (
    "cryptogenesis/founder_continuity.py", "cryptogenesis/pre_genesis_continuity.py",
)
# Browser releases also bind the public submission path used by this reader.
BROWSER_SUBMISSION_SOURCE = "cryptogenesis/submission.py"
BROWSER_ACCESS_SOURCE = "cryptogenesis/browser_access.py"
# The native SOV browser successor also imports the admission module from submission.
BROWSER_SOV_REPLAY_CLOSURE = "76f6406effe20a044ac8af1f60ce6139fa6815142817481a5f6628f057901b65"
REPOSITORY_ADMISSION_REPLAY_FILES = (
    "qualification/financial_continuity.py",
    "qualification/production_release.py",
    "qualification/repository_distribution.py",
    "qualification/repository_financial_admission.py",
    "qualification/testnet_prerelease.py",
)
REPOSITORY_ADMISSION_REPLAY_CLOSURE = "14d8f8ab0e99bea53e0dbb683b2e2c602305ffc845e41df55131a6f68cd33a1a"
EXPANDED_TEST_REPLAY_EXTRA_FILES = (
    "cryptogenesis/codec.py", "cryptogenesis/governance.py", "cryptogenesis/peer_tls.py",
    "qualification/live_peer.py", "qualification/round_transcript.py", "qualification/sustained_peer.py",
    "qualification/versioned_seals.py",
)
FEDERATION_REPLAY_EXTRA_FILES = ("cryptogenesis/native_federation.py",)
TRANSCENDENCE_REPLAY_EXTRA_FILES = (
    EXPANDED_TEST_REPLAY_EXTRA_FILES + FEDERATION_REPLAY_EXTRA_FILES + (
        "cryptogenesis/dynamic_sov_roster.py",
        "qualification/compact_native_certificate.py",
        "qualification/component_consensus.py",
        "qualification/component_topology.py",
        "qualification/component_transport.py",
        "qualification/peer_tls_fixture.py",
        "qualification/proof_components.py",
    )
)
TRANSCENDENCE_DELIVERY_FILES = (
    "cryptogenesis/dynamic_roster_policy.py",
    "cryptogenesis/monetary_activity.py",
    "qualification/repository_release_identity.py",
)
TRANSCENDENCE_CONTINUITY_FILES = ("cryptogenesis/roster_funding.py", "qualification/native_signer.py")
TRANSCENDENCE_COMMITTEE_FILES = ("cryptogenesis/native_committee_handoff.py", "cryptogenesis/validator_registry.py")
TRANSCENDENCE_MANAGED_FILES = ("cryptogenesis/validator_registry_governance.py",)
TRANSCENDENCE_RUNTIME_FILES = (
    "qualification/committee_test_transport.py", "qualification/component_operator.py",
    "qualification/remote_component_consensus.py",
)
_REPOSITORY_REPLAY_FILES = (DYNASTY_REPLAY_EXTRA_FILES + (BROWSER_SUBMISSION_SOURCE, BROWSER_ACCESS_SOURCE)
                            + REPOSITORY_ADMISSION_REPLAY_FILES)
_TRANSCENDENCE_REPLAY_FILES = _REPOSITORY_REPLAY_FILES + TRANSCENDENCE_REPLAY_EXTRA_FILES
_DELIVERY_REPLAY_FILES = _TRANSCENDENCE_REPLAY_FILES + TRANSCENDENCE_DELIVERY_FILES
_CONTINUITY_REPLAY_FILES = _DELIVERY_REPLAY_FILES + TRANSCENDENCE_CONTINUITY_FILES
_COMMITTEE_REPLAY_FILES = _CONTINUITY_REPLAY_FILES + TRANSCENDENCE_COMMITTEE_FILES
REPOSITORY_REPLAY_FILES_BY_PROFILE = {
    OPENING_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES + SUCCESSOR_ROSTER_REPLAY_FILES + SUCCESSION_REPLAY_FILES
        + ATOMIC_REPLAY_FILES + ("cryptogenesis/chartered_test.py", "cryptogenesis/panel_recovery_test.py",
                                 "cryptogenesis/chartered_procedure.py") + MACHINE_READER_FILES
    ),
    PANEL_TEST_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES + SUCCESSOR_ROSTER_REPLAY_FILES + SUCCESSION_REPLAY_FILES
        + ATOMIC_REPLAY_FILES + ("cryptogenesis/chartered_test.py", "cryptogenesis/panel_recovery_test.py")
    ),
    CHARTER_TEST_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES + SUCCESSOR_ROSTER_REPLAY_FILES + SUCCESSION_REPLAY_FILES
        + ATOMIC_REPLAY_FILES + ("cryptogenesis/chartered_test.py",)
    ),
    EXPANDED_RECOVERY_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES
    ),
    ADDRESS_RETRY_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES
    ),
    ATOMIC_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES + SUCCESSOR_ROSTER_REPLAY_FILES + SUCCESSION_REPLAY_FILES
        + ATOMIC_REPLAY_FILES
    ),
    PAIRED_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES + SUCCESSOR_ROSTER_REPLAY_FILES + SUCCESSION_REPLAY_FILES
    ),
    SUCCESSION_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES + SUCCESSOR_ROSTER_REPLAY_FILES + SUCCESSION_REPLAY_FILES
    ),
    OVERVIEW_RETRY_WALLET_PROFILE: (
        _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES
        + SUCCESSOR_QUALIFICATION_REPLAY_FILES
    ),
    RECEIPT_WALLET_PROFILE: _REPOSITORY_REPLAY_FILES,
    OBSERVED_RECEIPT_WALLET_PROFILE: _REPOSITORY_REPLAY_FILES,
    TRANSCENDENCE_WALLET_PROFILE: _TRANSCENDENCE_REPLAY_FILES,
    TRANSCENDENCE_DELIVERY_WALLET_PROFILE: _DELIVERY_REPLAY_FILES,
    TRANSCENDENCE_CONTINUITY_WALLET_PROFILE: _CONTINUITY_REPLAY_FILES,
    TRANSCENDENCE_COMMITTEE_WALLET_PROFILE: _COMMITTEE_REPLAY_FILES,
    TRANSCENDENCE_MANAGED_WALLET_PROFILE: _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES,
    TRANSCENDENCE_RUNTIME_WALLET_PROFILE: _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES,
    TRANSCENDENCE_INTAKE_WALLET_PROFILE: _COMMITTEE_REPLAY_FILES + TRANSCENDENCE_MANAGED_FILES + TRANSCENDENCE_RUNTIME_FILES,
}
REPOSITORY_REPLAY_FILES_BY_PROFILE[FORK_WALLET_PROFILE] = (
    REPOSITORY_REPLAY_FILES_BY_PROFILE[OPENING_WALLET_PROFILE] + FORK_REPLAY_FILES
)
REPOSITORY_REPLAY_FILES_BY_PROFILE[V6_WALLET_PROFILE] = (
    REPOSITORY_REPLAY_FILES_BY_PROFILE[FORK_WALLET_PROFILE] + V6_REPLAY_FILES
)
REPOSITORY_REPLAY_FILES_BY_PROFILE[V7_WALLET_PROFILE] = (
    REPOSITORY_REPLAY_FILES_BY_PROFILE[V6_WALLET_PROFILE] + V7_REPLAY_FILES
)
REPOSITORY_REPLAY_FILES_BY_PROFILE[COMBINED_WALLET_PROFILE] = (
    REPOSITORY_REPLAY_FILES_BY_PROFILE[V7_WALLET_PROFILE] + COMBINED_REPLAY_FILES
)
BROWSER_WALLET_REPLAY_CLOSURES = {
    DYNASTY_WALLET_PROFILE: {"67f09649bebe4ac89104a5660a2a1862ab970f69e47bead3a86633a4b1fd0771"},
    DYNASTY_HANDOFF_WALLET_PROFILE: {"d7b4c56907a7a9dfe6753f5332c589b1aec717de5a6bef7075331b263e28825b"},
    FOUNDER_RESERVE_WALLET_PROFILE: {"88af6e07931ca34d6c0f2d523740ab811fa5926801e16d05b38021b75340c96b"},
    FOUNDER_DEPLOYMENT_WALLET_PROFILE: {"6fd6da58d48272208f26b5060cd6385423c5218ae057c04195335a27492742c5"},
    WALLET_JOURNEY_LIFETIME_PROFILE: {"c6597a8956afee6437b96009b96be11fc1df2a126caab73e1456cb527f94f033"},
    DYNASTY_HANDOFF_WALLET_JOURNEY_PROFILE: {
        "88465ea3d9b4949856c12e58fdce850a1f5d73b0bd8047648c9aecd5e3cf9a22",
        "ea6557f32762b7af2bee7b7475483902e27391324ad01ec3291f0e7ced9cb87c",  # Post-expiry adjudication
    },
    DYNASTY_SEPARATE_PAYOUT_PROFILE: {
        "e2382b825b7bede3e65f688b8a514827df864e6ba851110ff892a20535d95966",
        "1ef46e987e982d9b67d7948fbddf4da912a08f453e30afa2a491f32d13f8e22e",  # Release before Genesis activation
    },
    FOUNDER_WITNESS_WALLET_PROFILE: {
        "1d4375f22aa7121930c474e58218579b6f9cdabe26c6482e331a54001fe01f48",  # Independent checkpoint witnesses
        "1e5dba3b3d2842c0a2cf83a1a46d24ac7ccab080498aedf8fef9c1ee64129557",  # Individual authorization windows
    },
    FOUNDER_AUTHORITY_WALLET_PROFILE: {
        "f577f972e9ce4ca5556e60b02517b486c7ae5de53d65c4cbbbc89677d081ab6f",
        "0b503b6bd21e201936d1030eb9fd88d4a109fa6ed2ebd700c8684dc3d526455c",
        "8b1d7d71e2d18a0feb1fb9ddc0d2e06350f6b43f74890798a750db9a97ea5aad",  # Founder-designated contingency recovery
    },
    EXPANDED_TEST_WALLET_PROFILE: "84613b6e5042db6f66769fed15f579570f226c531fdc2fa1ef9907b106f92756",
    COMPONENT_TEST_WALLET_PROFILE: "a8a4e5a48e26125dc24d8f231a0e9488211518929d571a732926965112907a05",
    FEDERATION_TEST_WALLET_PROFILE: "44bb40cb4746a516d20cd72fd8849f36324a72fc121f2f670062146533366097",
    FEDERATION_CUSTODY_WALLET_PROFILE: "099c43d24c80abe188156ed89c55521c6400429c27407b508db93c643ec419b8",
    "e971c9f3ac8de01d12877f0d24cac796474aee981e528158fbcdb6dc51d3bf78":
        {"9ca62517a0e7880d6f2dbfb6c929aa5571bf1a5e422c2075b6eb249a3d44de90"},
    "17f98e107805bcbc4ecd6a4264dfd3f98b6b882aee3e0e8773e273d05fa2a377":
        {"96660c93a437e2042edd6cb3c29b6269be2d2d8f9af2b43ef4bfc2973237e78e"},  # With TEST validator expansion
    "de0b626fab10e1b9d7b0b5d9f04342d5e6cb6c2cee004a0fb770f6f74386f1f5":
        {"c4d2d4bf22ca58b25b71511e95ae72fc9be04070273ed3e70d145f4bd178bf82"},  # Certified founding boundary
}
COMPENSATION_REPLAY_PROFILES = {
    COMPENSATION_WALLET_PROFILE: COMPENSATION_REPLAY_CLOSURE,
    "ab3447802bb3fe34bb7f4caa671abb366dc3d4388ada13b91de6711e7aabc192":
        "d58d9ae4aa5dac4105022294b0e700fe9011396e9573d0c672160ff3b556b8fe",
    "c53a4158014347987ff8e63a895a02c40bd80ae94bf1be62150a969e230a7d96":
        "50edbbd3a28b7c0705cd161de77bfa6b282449be3a036a6842a6593248fd5bf3",
}


# These route fixtures are an independent schedule for the packet contents retained by the producer.
# (semantic packet, distance in metres, extra queueing seconds, deliberately lost)
ROUTES = {
    "ga-lost": ("lot-a-grant", 384400000, 0, True),
    "ga": ("lot-a-grant", 225000000000, 7, False),
    "gb": ("lot-b-grant", 384400000, 4, False),
    "gb-copy": ("lot-b-grant", 384400000, 6, False),
    "gc-early": ("lot-c-grant", 300000000, 2, False),
    "da-lost": ("lot-a-decision", 384400000, 0, True),
    "da": ("lot-a-decision", 225000000000, 3, False),
    "db": ("lot-b-decision", 384400000, 0, False),
    "db-copy": ("lot-b-decision", 300000000, 3, False),
    "gc-retry": ("lot-c-grant", 225000000000, 4, False),
    "isolation-retry": ("lot-c-grant", C * 4 * 365 * 86400, 0, False),
}
CLOCKS = [
    (0, True),
    (7200, True),
    (7200, False),
    (7201, True),
    (8060, True),
    (8060, False),
    (10000, False),
    (10000 + 4 * 365 * 86400, True),
]
ARRIVALS = ["gc-early", "gb", "gb-copy", "ga", "db", "db-copy", "da", "gc-retry"]
CONTROLS = {
    "origin-before-upgrade",
    "insufficient-governors",
    "timeout-origin-refund",
    "destination-before-upgrade",
    "unauthorized-origin",
    "substituted-funding",
    "contradict-use",
    "contradict-return",
    "stale-signer-copy",
    "local-use-before-origin-learns",
    "wrong-recipient-lot-a",
    "unilateral-lot-a",
    "repeated-native-lot-a",
    "wrong-recipient-lot-b",
    "unilateral-lot-b",
    "repeated-native-lot-b",
    "unreachable-facility-held",
    "queue-bound",
}


def native_evidence(directory, authority, head, backend):
    operations = authority["operations"]
    genesis = wallet.read_json(directory / "genesis.json")
    check(
        head["height"] == 5 and head["chain_id"] == authority["chain_id"],
        "unexpected terminal native profile",
    )
    paths = sorted((directory / "seals").iterdir())
    check(
        [p.name for p in paths] == [f"{n:08d}.json" for n in range(1, 6)], "unexpected native seal inventory"
    )
    seals = [wallet.read_json(p) for p in paths]
    transactions = {}
    with closing(
        NativeHistory(genesis, head["chain_id"], seal_reader(directory / "seals"), backend=backend)
    ) as history:
        ledgers = [history.ledger]
        for h, seal in enumerate(seals, 1):
            (tx,) = seal["native_block"]["body"]["transactions"]
            op = operations[h - 1 if h <= 3 else h - 4]
            if h <= 3:
                actor, to, amount = op["sponsor"], op["vault"], op["principal"] + op["fee"]
            else:
                actor, to, amount = (
                    op["vault"],
                    op["beneficiary"] if h == 4 else op["sponsor"],
                    op["principal"],
                )
                verify_intent(authority, op, "use" if h == 4 else "return", tx["body"])
                check(
                    tx["body"]["valid_until"] > h + 1,
                    "repeated closure must remain within its validity window",
                )
            check(
                tx["body"]["actor"] == actor
                and tx["body"]["kind"] == "transfer"
                and tx["body"]["payload"] == {"to": to, "amount": amount, "fee": op["fee"]},
                "native transfer differs from the frozen financial terms",
            )
            history.advance(h, ledger.block_id(seal["native_block"]["body"]))
            transactions[h] = tx
            ledgers.append(history.ledger)
        check(state_head(ledgers[-1]) == head, "native history differs from trusted terminal head")
    return genesis, seals, transactions, ledgers


def public_packets(directory, operations, seals):
    packets, wire_bytes = {}, {}
    for h, op in enumerate(operations, 1):
        key = op["id"] + "-grant"
        packets[key] = wallet.read_json(directory / "messages" / (key + ".json"))
        wire_bytes[key] = canonical({"packet": packets[key], "seals": seals[:h]})
        if h <= 2:
            key = op["id"] + "-decision"
            packets[key] = wallet.read_json(directory / "messages" / (key + ".json"))
            wire_bytes[key] = canonical({"packet": packets[key]})
    check(
        {p.name for p in (directory / "messages").iterdir()} == {k + ".json" for k in packets},
        "unexpected public domain message inventory",
    )
    return packets, wire_bytes


def read_snapshot(path, want, packets):
    check(
        0 < path.stat().st_size <= 1024 * 1024,
        "public domain journal is outside its frozen laboratory envelope",
    )
    check(
        audit_copy(path, want["journal_pin"]) == want,
        "durable public snapshot differs from reconstructed journal",
    )
    with closing(connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        for op, g, d in db.execute("SELECT id,grant,decision FROM lot"):
            check(
                loads(g) == packets[op + "-grant"]
                and (loads(d) if d else None) == packets.get(op + "-decision"),
                "SQLite contains different signed packets from the verified public history",
            )


def verify_source_files(source, recorded, installed_root):
    installed = {name: sha256((installed_root / name).read_bytes()).hexdigest() for name in FILES}
    if source == HISTORICAL_PRODUCER:
        check(
            sha256(canonical(recorded)).hexdigest() == HISTORICAL_FILES,
            "archived producer dependencies differ from the enrolled historical Git tree",
        )
        check(
            sha256(canonical(installed)).hexdigest() in REPLAY_FILE_PROFILES,
            "installed dependencies differ from the enrolled historical replay profiles",
        )
        installed.update({name: sha256((installed_root / name).read_bytes()).hexdigest() for name in READER_EXTRA_FILES})
        wallet_profile = sha256(canonical(installed)).hexdigest()
        authenticated_profile = AUTHENTICATED_STORAGE_REPLAY_PROFILES.get(wallet_profile)
        compensation_closure = COMPENSATION_REPLAY_PROFILES.get(wallet_profile)
        wide_closures = WIDE_WALLET_REPLAY_PROFILES.get(wallet_profile)
        if wallet_profile in (PAYMENT_WALLET_PROFILE, DESKTOP_WALLET_PROFILE) or wide_closures is not None:
            extras = (RESOURCE_REPLAY_EXTRA_FILES + TEMPORAL_REPLAY_EXTRA_FILES
                      + DIRECT_TIMED_REPLAY_EXTRA_FILES + AUTHENTICATED_STORAGE_REPLAY_EXTRA_FILES
                      + (WALLET_HANDOFF_CODEC, COMPENSATION_SOURCE) + PAYMENT_WALLET_EXTRA_FILES)
            expected_closures = {PAYMENT_WALLET_CLOSURE}
            if wallet_profile == DESKTOP_WALLET_PROFILE or wide_closures is not None:
                extras += DESKTOP_WALLET_EXTRA_FILES
                expected_closures = {DESKTOP_WALLET_CLOSURE}
            if wide_closures is not None:
                extras += WIDE_WALLET_EXTRA_FILES
                expected_closures = wide_closures
            if wallet_profile == FOUNDER_AUTHORITY_WALLET_PROFILE:
                extras += FOUNDER_AUTHORITY_REPLAY_EXTRA_FILES
            elif wallet_profile == FOUNDER_WITNESS_WALLET_PROFILE:
                extras += FOUNDER_WITNESS_REPLAY_EXTRA_FILES
            elif wallet_profile in (FOUNDER_RESERVE_WALLET_PROFILE, FOUNDER_DEPLOYMENT_WALLET_PROFILE,
                                    WALLET_JOURNEY_LIFETIME_PROFILE):
                extras += FOUNDER_RESERVE_REPLAY_EXTRA_FILES
            elif wallet_profile in (DYNASTY_WALLET_PROFILE, DYNASTY_HANDOFF_WALLET_PROFILE,
                                    DYNASTY_HANDOFF_WALLET_JOURNEY_PROFILE, DYNASTY_SEPARATE_PAYOUT_PROFILE):
                extras += DYNASTY_REPLAY_EXTRA_FILES
            elif wallet_profile in REPOSITORY_REPLAY_FILES_BY_PROFILE:
                # Never admit a shorter browser or pre-admission inventory for this reader.
                extras += REPOSITORY_REPLAY_FILES_BY_PROFILE[wallet_profile]
            for name in extras:
                check((installed_root / name).is_file(),
                      "installed wallet handoff codec is missing" if name == WALLET_HANDOFF_CODEC
                      else "installed validator compensation source is missing" if name == COMPENSATION_SOURCE
                      else "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
                installed[name] = sha256((installed_root / name).read_bytes()).hexdigest()
            if (wallet_profile == TRANSCENDENCE_INTAKE_WALLET_PROFILE
                    and installed["qualification/repository_distribution.py"] in
                    {SUCCESSOR_DISTRIBUTION_SHA256, RECONCILED_DISTRIBUTION_SHA256}):
                for name in SUCCESSOR_QUALIFICATION_REPLAY_FILES:
                    path = installed_root / name
                    check(path.is_file(),
                          "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
                    installed[name] = sha256(path.read_bytes()).hexdigest()
                expected_closures = ({SUCCESSOR_QUALIFICATION_DOMAIN_CLOSURE, SUCCESSOR_DUTY_DOMAIN_CLOSURE}
                                     if installed["qualification/repository_distribution.py"] == SUCCESSOR_DISTRIBUTION_SHA256
                                     else {RECONCILED_DOMAIN_CLOSURE, PREVIOUS_RECONCILED_DOMAIN_CLOSURE})
            approved = sha256(canonical(installed)).hexdigest() in expected_closures
            if wallet_profile == COMBINED_WALLET_PROFILE:
                path = installed_root / CAPACITY_WALLET_RPC_SOURCE
                check(path.is_file(),
                      "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
                installed[CAPACITY_WALLET_RPC_SOURCE] = sha256(path.read_bytes()).hexdigest()
                if approved:
                    approved = installed[CAPACITY_WALLET_RPC_SOURCE] == PRIOR_CAPACITY_WALLET_RPC_SHA256
                else:
                    approved = sha256(canonical(installed)).hexdigest() == CAPACITY_WALLET_RPC_DOMAIN_CLOSURE
            if not approved and wallet_profile == PANEL_TEST_WALLET_PROFILE:
                # The panel and span readers predate the interpreter. Their full
                # digests are the only accepted shorter inventories for this selector.
                name = "cryptogenesis/chartered_procedure.py"
                path = installed_root / name
                check(path.is_file(),
                      "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
                installed[name] = sha256(path.read_bytes()).hexdigest()
                approved = sha256(canonical(installed)).hexdigest() == PROCEDURE_TEST_DOMAIN_CLOSURE
                if not approved:
                    for name in MACHINE_READER_FILES:
                        path = installed_root / name
                        check(path.is_file(),
                              "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
                        installed[name] = sha256(path.read_bytes()).hexdigest()
                    approved = sha256(canonical(installed)).hexdigest() == MACHINE_TEST_DOMAIN_CLOSURE
            if not approved and wallet_profile in (ADDRESS_RETRY_WALLET_PROFILE, OVERVIEW_RETRY_WALLET_PROFILE):
                # The successor's prerelease gate imports the job conclusion rules.
                # Its 99-file prefix alone is never an enrolled inventory.
                for name in SUCCESSOR_ROSTER_REPLAY_FILES:
                    path = installed_root / name
                    check(path.is_file(),
                          "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
                    installed[name] = sha256(path.read_bytes()).hexdigest()
                roster_closures = ({V333_OVERVIEW_DOMAIN_CLOSURE}
                                   if wallet_profile == OVERVIEW_RETRY_WALLET_PROFILE
                                   else {SUCCESSOR_ROSTER_DOMAIN_CLOSURE, V333_DOMAIN_CLOSURE})
                approved = sha256(canonical(installed)).hexdigest() in roster_closures
            browser_closures = BROWSER_WALLET_REPLAY_CLOSURES.get(wallet_profile)
            if not approved and browser_closures is not None:
                submission_source = installed_root / BROWSER_SUBMISSION_SOURCE
                check(submission_source.is_file(), "installed browser submission source is missing")
                installed[BROWSER_SUBMISSION_SOURCE] = sha256(submission_source.read_bytes()).hexdigest()
                if wallet_profile in (EXPANDED_TEST_WALLET_PROFILE, COMPONENT_TEST_WALLET_PROFILE,
                                      *FEDERATION_WALLET_PROFILES):
                    extended = EXPANDED_TEST_REPLAY_EXTRA_FILES
                    if wallet_profile in FEDERATION_WALLET_PROFILES:
                        extended += FEDERATION_REPLAY_EXTRA_FILES
                    for name in extended:
                        path = installed_root / name
                        check(path.is_file(), "installed expanded TEST replay dependency is missing")
                        installed[name] = sha256(path.read_bytes()).hexdigest()
                approved = sha256(canonical(installed)).hexdigest() in browser_closures
                if not approved and wallet_profile == DYNASTY_SEPARATE_PAYOUT_PROFILE:
                    admission_source = installed_root / BROWSER_ACCESS_SOURCE
                    if admission_source.is_file():
                        installed[BROWSER_ACCESS_SOURCE] = sha256(admission_source.read_bytes()).hexdigest()
                        approved = sha256(canonical(installed)).hexdigest() == BROWSER_SOV_REPLAY_CLOSURE
                        if not approved and all((installed_root / name).is_file()
                                                for name in REPOSITORY_ADMISSION_REPLAY_FILES):
                            installed.update({name: sha256((installed_root / name).read_bytes()).hexdigest()
                                              for name in REPOSITORY_ADMISSION_REPLAY_FILES})
                            approved = sha256(canonical(installed)).hexdigest() == REPOSITORY_ADMISSION_REPLAY_CLOSURE
            check(approved,
                  "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
            return
        if authenticated_profile is not None or wallet_profile == WALLET_HANDOFF_BASE or compensation_closure is not None:
            extras = (RESOURCE_REPLAY_EXTRA_FILES + TEMPORAL_REPLAY_EXTRA_FILES
                      + DIRECT_TIMED_REPLAY_EXTRA_FILES + AUTHENTICATED_STORAGE_REPLAY_EXTRA_FILES)
            if wallet_profile == WALLET_HANDOFF_BASE or compensation_closure is not None:
                check((installed_root / WALLET_HANDOFF_CODEC).is_file(), "installed wallet handoff codec is missing")
                extras += (WALLET_HANDOFF_CODEC,)
                authenticated_profile = WALLET_HANDOFF_CLOSURES
            if compensation_closure is not None:
                check((installed_root / COMPENSATION_SOURCE).is_file(), "installed validator compensation source is missing")
                extras += (COMPENSATION_SOURCE,)
                authenticated_profile = {compensation_closure}
            installed.update({name: sha256((installed_root / name).read_bytes()).hexdigest() for name in extras})
            check(sha256(canonical(installed)).hexdigest() in authenticated_profile,
                  "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
            return
        if wallet_profile == RESOURCE_WALLET_PROFILE:
            installed.update({name: sha256((installed_root / name).read_bytes()).hexdigest()
                              for name in RESOURCE_REPLAY_EXTRA_FILES})
            wallet_profile = sha256(canonical(installed)).hexdigest()
        elif wallet_profile in (TEMPORAL_WALLET_PROFILE, TIMED_GOVERNANCE_WALLET_PROFILE):
            installed.update({name: sha256((installed_root / name).read_bytes()).hexdigest()
                              for name in RESOURCE_REPLAY_EXTRA_FILES + TEMPORAL_REPLAY_EXTRA_FILES})
            wallet_profile = sha256(canonical(installed)).hexdigest()
            extended = DIRECT_TIMED_REPLAY_PROFILES.get(wallet_profile)
            if extended is not None:
                installed.update({name: sha256((installed_root / name).read_bytes()).hexdigest()
                                  for name in DIRECT_TIMED_REPLAY_EXTRA_FILES})
                check(sha256(canonical(installed)).hexdigest() == extended,
                      "installed wallet and native inspection dependencies differ from the enrolled replay profiles")
                return
        check(
            wallet_profile in WALLET_REPLAY_PROFILES
            or wallet_profile in (RESOURCE_REPLAY_PROFILE, TEMPORAL_REPLAY_PROFILE),
            "installed wallet and native inspection dependencies differ from the enrolled replay profiles",
        )
    else:
        check(installed == recorded, "installed producer dependencies differ from the qualified source")


def verify(directory, head, trusted_authority, trusted_trace, source, crypto_path):
    begin = perf_counter_ns()
    authority = wallet.read_json(directory / "authority.json")
    trace = wallet.read_json(directory / "trace.json")
    check(
        pin("execution-trace", trace) == trusted_trace
        and trace["schema"] == TRACE
        and trace["source"] == source
        and trace["head"] == head
        and trace["authority"] == trusted_authority
        and trace["prospective_commit"] == FROZEN,
        "public evidence differs from independently selected pins",
    )
    verify_source_files(source, trace["source_files"], Path(__file__).resolve().parents[1])
    genesis = wallet.read_json(directory / "genesis.json")
    validate_authority(authority, trusted_authority, genesis, source)
    backend = StandardCrypto(memory_library=str(crypto_path))
    genesis, seals, txs, chains = native_evidence(directory, authority, head, backend)
    ops = authority["operations"]
    check(trace["operations"] == ops, "trace operations differ from the pinned authority")
    packets, raw = public_packets(directory, ops, seals)
    upgrade = wallet.read_json(directory / "enable-v2.json")
    verify_epoch(backend, genesis, authority, upgrade)
    bad = wallet.read_json(directory / "controls" / "wrong-origin.json")
    check(set(trace["controls"]) == CONTROLS, "adverse control inventory differs")
    account_states = [physical(chain, ops) for chain in chains]
    phases, seen_refusals, emitted = {}, {}, deque()
    controls = trace["controls"]
    clocks, arrivals, granted, origin_decisions = [], [], set(), set()
    inbox = deque()
    counts = Counter()
    h = 0
    current_tick, isolated = 0, False
    chronology = []
    trusted_recoveries = {}
    queue_sizes = {"sent": 0, "dropped": 0, "delivered": 0}
    economic_order = []
    with TemporaryDirectory(prefix="keyless-domain-reader-") as temporary, ExitStack() as stack:
        private = Path(temporary)
        journals = {}
        for role in (SOURCE, DEST):
            path = private / role
            path.mkdir()
            journals[role] = Journal(path, role, authority, genesis, backend, create=True)
            stack.callback(journals[role].close)
        src, dst = journals[SOURCE], journals[DEST]
        simulator = Wire(
            private / "wire.sqlite", lambda action, **fields: emitted.append({"action": action, **fields})
        )
        stack.callback(simulator.close)

        def control(label):
            early = {"op": "lot-c", "funding": packets["lot-c-grant"]["body"]["funding"], "seals": seals[:3]}
            closures = {"lot-a": txs[4]["body"], "lot-b": txs[5]["body"]}
            if label == "origin-before-upgrade":
                src.execute("issue", early)
            elif label == "insufficient-governors":
                two = {"body": upgrade["body"], "approvals": dict(list(upgrade["approvals"].items())[:2])}
                src.execute("enable", {"certificate": two})
            elif label == "destination-before-upgrade":
                name, payload = inbox.popleft()
                check(name == "gc-early", "unexpected early-version test delivery")
                dst.execute("receive_grant", payload)
            elif label == "unauthorized-origin":
                dst.execute("receive_grant", {"packet": bad, "seals": seals[:1]})
            elif label == "substituted-funding":
                dst.execute("receive_grant", {"packet": packets["lot-a-grant"], "seals": seals[:2]})
            elif label in {
                "timeout-origin-refund",
                "local-use-before-origin-learns",
                "unreachable-facility-held",
            }:
                t = ops[2] if label == "unreachable-facility-held" else ops[0]
                body = chains[h].transaction(
                    "transfer", t["vault"], {"to": t["sponsor"], "amount": t["principal"]}, valid_for=1
                )
                src.execute("cosign", {"op": t["id"], "body": body})
            elif label in {"contradict-use", "contradict-return"}:
                op, choice = ("lot-a", "return") if label == "contradict-use" else ("lot-b", "use")
                dst.execute("choose", {"op": op, "choice": choice})
            elif label == "stale-signer-copy":
                audit_copy(private / "old.sqlite", dst.execute("state", {})["journal_pin"])
            elif label.startswith("wrong-recipient-"):
                op = label.removeprefix("wrong-recipient-")
                body = closures[op]
                wrong_to = ops[0]["sponsor"] if op == "lot-a" else ops[1]["beneficiary"]
                dst.execute(
                    "cosign", {"op": op, "body": {**body, "payload": {**body["payload"], "to": wrong_to}}}
                )
            elif label.startswith("unilateral-"):
                op = label.removeprefix("unilateral-")
                tx = txs[4 if op == "lot-a" else 5]
                one = ledger.PQ_ONLY_ALGORITHMS[0]
                chains[h].prepare_block([ledger.envelope(tx["body"], {one: tx["signatures"][one]})])
            elif label.startswith("repeated-native-"):
                tx = txs[4 if label.endswith("lot-a") else 5]
                check(tx["body"]["valid_until"] >= h + 1, "duplicate control reached expiry first")
                chains[h].prepare_block([tx])
            elif label == "queue-bound":
                simulator.send("overflow", raw["lot-c-grant"], distance=C)
            else:
                raise AssertionError("unrecognized control " + label)

        for index, event in enumerate(trace["events"], 1):
            action, op = event["action"], event["op"]
            check(event["seq"] == index, "noncontiguous observation chronology")
            counts[action] += 1
            if action == "clock":
                current_tick, isolated = event["transport_s"], event["isolated"]
                clocks.append((current_tick, isolated))
                simulator.advance(current_tick, isolated=isolated)
            elif action in {"send", "drop"}:
                name = event["packet"]
                semantic, distance, jitter, loss = ROUTES[name]
                check(
                    (action == "drop") == loss
                    and event["due"] - event["sent"] == (distance + C - 1) // C + jitter,
                    "route schedule does not respect the frozen causal propagation floor",
                )
                simulator.send(name, raw[semantic], distance=distance, jitter=jitter, loss=loss)
                queue_sizes["dropped" if loss else "sent"] += len(raw[semantic])
            elif action == "delivery":
                if not emitted:
                    inbox.extend(simulator.deliveries())
                arrivals.append(event["packet"])
                queue_sizes["delivered"] += event["bytes"]
            if action in {"clock", "send", "drop", "delivery"}:
                check(
                    bool(emitted)
                    and emitted.popleft() == {k: v for k, v in event.items() if k not in {"seq", "op"}},
                    "public packet contents, scheduling, ordered delivery or clocks differ",
                )
                continue
            check(not emitted, "incomplete due-message batch")
            if action == "refusal":
                label = event["case"]
                check(
                    label in CONTROLS and label not in seen_refusals and controls[label] == event["reason"],
                    "invalid refusal identity or observation",
                )
                try:
                    control(label)
                except ValueError as error:
                    check(str(error) == controls[label], "independent refusal reason differs for " + label)
                    seen_refusals[label] = str(error)
                else:
                    raise ValueError("public-only control unexpectedly succeeded: " + label)
            elif action == "transport_restore":
                result = simulator.reopen()
                check(
                    result["before"] == result["reopened"] == event["before"] == event["reopened"]
                    and event["before"]["count"] == 4
                    and trace["transport_recovery"]
                    == {k: event[k] for k in ("before", "reopened", "reopen_ns")},
                    "durable wire restoration differs",
                )
            elif action == "timeout":
                check(
                    current_tick == event["elapsed_s"] == 7200
                    and isolated
                    and event["disposition"] == "hold",
                    "timeout changed escrow authority",
                )
                copyfile(private / DEST / "journal.sqlite", private / "old.sqlite")
            elif action == "enable":
                check(
                    event["version"] == 2 and not journals[event["domain"]].enabled(),
                    "unexpected domain upgrade",
                )
                journals[event["domain"]].execute("enable", {"certificate": upgrade})
            elif action == "issue":
                n = [t["id"] for t in ops].index(op) + 1
                g = packets[op + "-grant"]
                check(
                    phases[op] == "fund"
                    and op not in granted
                    and event["commitment"] == pin("grant", g["body"])
                    and verify_grant(genesis, authority, g, seals[:n], src.enabled(), backend) == op,
                    "unbacked or duplicate issue",
                )
                with src.transaction():
                    src.record_grant(op, g)
                granted.add(op)
            elif action in {"grant", "idempotent_grant"}:
                name, payload = inbox.popleft()
                check(
                    ROUTES[name][0] == op + "-grant" and op in granted,
                    "grant precedes its authenticated delivery",
                )
                before = dst.execute("state", {})
                dst.execute("receive_grant", payload)
                if action == "idempotent_grant":
                    check(
                        op in before["lots"] and before == dst.execute("state", {}),
                        "duplicate grant changed state",
                    )
                else:
                    check(
                        op not in before["lots"]
                        and event["message_pin"] == pin("grant", payload["packet"]["body"]),
                        "destination accepted the wrong grant",
                    )
            elif action in {"use", "return"}:
                check(isolated, "local economic decision was required to complete while offline")
                g = packets[op + "-grant"]
                p = packets[op + "-decision"]
                check(
                    verify_decision(authority, g, p, backend) == action
                    and event["message_pin"] == pin("decision", p["body"]),
                    "wrong destination decision",
                )
                with dst.transaction():
                    dst.store_decision(op, action, p)
            elif action == "crash":
                domain = event["domain"]
                if domain == SOURCE:
                    name, payload = inbox[0]
                    check((op, name) == ("lot-b", "db"), "source crash lacks authenticated return delivery")
                    src.execute("receive_decision", payload)
                else:
                    check((op, domain) == ("lot-a", DEST), "wrong destination crash boundary")
                role = "source" if domain == SOURCE else "destination"
                obs = trace["process_faults"][role]
                check(
                    event["signal"] == obs["signal"] == "SIGKILL"
                    and event["exit_code"] == obs["exit_code"] == -9
                    and obs["before"] == obs["reopened"] == journals[domain].execute("state", {})
                    and type(obs["signal_to_verified_reopen_ns"]) is int
                    and obs["signal_to_verified_reopen_ns"] > 0,
                    "recorded process restoration differs from authenticated durable state",
                )
                trusted_recoveries[role] = obs["before"]["journal_pin"]
            elif action == "decide_seen":
                name, payload = inbox.popleft()
                check(
                    ROUTES[name][0] == op + "-decision"
                    and event["retry"] == (op in origin_decisions)
                    and event["message_pin"] == pin("decision", payload["packet"]["body"]),
                    "origin acknowledgment does not bind delivered bytes",
                )
                src.execute("receive_decision", payload)
                origin_decisions.add(op)
            elif action == "safe_halt":
                check(
                    op == "lot-c"
                    and isolated
                    and current_tick == CLOCKS[-1][0]
                    and op not in origin_decisions,
                    "unreachable facility spuriously gained finality",
                )
            elif action not in {"fund", "pay", "refund"}:
                raise ValueError("unrecognized trace action")
            if action in {"fund", "pay", "refund"}:
                h += 1
                check(
                    h <= 5
                    and event["native_transaction"] == transaction_id(txs[h])
                    and (action == "fund" or op in origin_decisions),
                    "unbacked or repeated native custody effect",
                )
            if action in {"fund", "grant", "use", "return", "pay", "refund"}:
                next_phase(phases, action, op)
                check(
                    event["native_height"] == h
                    and event["reconciliation"] == reconcile(account_states[h], phases, ops),
                    "economic projection differs from independently certified native custody",
                )
                economic_order.append([action, op])
                if action in {"fund", "pay", "refund"}:
                    chronology.append(
                        {
                            "height": h,
                            "action": action,
                            "operation": op,
                            "transaction": transaction_id(txs[h]),
                        }
                    )
        check(
            not emitted and not inbox and clocks == CLOCKS and arrivals == ARRIVALS,
            "transport schedule, pending delivery or modeled isolation differs",
        )
        check(
            set(seen_refusals) == CONTROLS
            and set(trusted_recoveries) == {"source", "destination"}
            and counts["timeout"]
            == counts["safe_halt"]
            == counts["transport_restore"]
            == counts["idempotent_grant"]
            == 1
            and counts["crash"] == counts["enable"] == 2
            and counts["drop"] == 2
            and counts["send"] == 72
            and counts["decide_seen"] == 3
            and counts["issue"] == 3
            and h == 5
            and phases == {"lot-a": "pay", "lot-b": "refund", "lot-c": "grant"},
            "mandatory campaign gates differ",
        )
        check(
            trace["spool_terminal"] == simulator.snapshot()
            and simulator.status()[3] == trace["peak_queued_messages"] == QUEUE_LIMIT
            and trace["spool_terminal"]["count"] == QUEUE_LIMIT,
            "public terminal queue differs",
        )
        for domain, journal in journals.items():
            view = journal.execute("state", {})
            check(
                view == trace["local_final"][domain] and view["epoch"] == 2, "terminal domain journal differs"
            )
            path = directory / "snapshots" / (domain + ".sqlite")
            check(trace["durable_bytes"][domain] == path.stat().st_size, "retained SQLite size differs")
            read_snapshot(path, view, packets)
        comparison = reference(private, ops)
        check(
            comparison["decisions"]
            == trace["centralized_reference"]["decisions"]
            == {"lot-a": "use", "lot-b": "return", "lot-c": "held"},
            "online reference disposition differs",
        )

    def expect_refusal(exercise, reason):
        try:
            exercise()
        except ValueError as error:
            check(str(error) == reason, "public counterexample refused for an unrelated reason")
            return str(error)
        raise ValueError("public counterexample unexpectedly passed")

    extra = {}
    for height in (4, 5):
        tx = txs[height]
        for family in ledger.PQ_ONLY_ALGORITHMS:
            one = ledger.envelope(tx["body"], {family: tx["signatures"][family]})
            extra[f"one-family-{height}-{family}"] = expect_refusal(
                lambda: chains[height - 1].prepare_block([one]),
                "insufficient distinct active signature families",
            )
    extra["other-genuine-funded-lot"] = expect_refusal(
        lambda: verify_funding(
            genesis, authority, ops[0], packets["lot-b-grant"]["body"]["funding"], seals[:2], backend
        ),
        "certified native funding does not exclusively back this allocation",
    )
    expected_sizes = {t["id"]: len(raw[t["id"] + "-grant"]) for t in ops}
    check(trace["public_wire_bytes"] == expected_sizes, "packet sizes differ")
    last = account_states[-1]
    first = account_states[0]
    deltas = {
        who: balance - first["accounts"][who]
        for who, balance in last["accounts"].items()
        if balance != first["accounts"][who]
    }
    check(
        deltas == {"collector": 10, "sponsor-0": -25, "sponsor-1": -15, "worker-0": 17},
        "unexpected native account deltas",
    )
    return {
        "schema": "stellar.domain-escrow-cold-readback.v1",
        "source": source,
        "prospective_commit": FROZEN,
        "head": head,
        "authority": trusted_authority,
        "trace_pin": trusted_trace,
        "transactions": chronology,
        "terminal": phases,
        "native_account_deltas": deltas,
        "economic_steps": economic_order,
        "terminal_custody": reconcile(last, phases, ops),
        "native_fees_collected": deltas["collector"],
        "domain_recovery_pins": trusted_recoveries,
        "public_sqlite_bytes": trace["durable_bytes"],
        "wire_recovery": trace["transport_recovery"]["before"],
        "wire_terminal": trace["spool_terminal"],
        "wire_observed_bytes": queue_sizes,
        "wire_grant_bytes": expected_sizes,
        "wire_delivery_order": arrivals,
        "signed_native_seal_bytes": sum(len(canonical(s)) for s in seals),
        "governor_approvals": sorted(upgrade["approvals"]),
        "adverse_controls_replayed": dict(sorted(seen_refusals.items())),
        "additional_public_refusals": extra,
        "centralized_decisions": comparison["decisions"],
        "cold_elapsed_ns": perf_counter_ns() - begin,
    }
