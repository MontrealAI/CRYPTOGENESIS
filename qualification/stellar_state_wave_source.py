"""Authenticate the historical state writer and its independently reviewed executing source."""

from hashlib import sha256

from cryptogenesis.codec import canonical


HISTORICAL_PRODUCER = "9be4f644d76776a280388b81f98db1d242588146"
HISTORICAL_FILES = "68578daa88efff53879e44e7891ad7a0e54c98be8acf484f0b48fb2b98187afd"
READER_PROFILES = {
    HISTORICAL_FILES,
    "054b6ed22a52b3ba2cdd9ed6081702e9b322fa3cad183d4057c3ea17de92d771",  # 40762b2, terminal Jobs
}

# The original writer's file list remains fixed. The two newer reader profiles
# additionally bind the introduced execution, receipt and live-clock paths.
RESOURCE_READER_FILES = (
    "qualification/wallet_journey.py",
    "sovereign_compute/evm_review.py",
    "sovereign_compute/native.py",
    "sovereign_compute/native_sdk.py",
    "sovereign_compute/prague_client.py",
    "sovereign_compute/prague_resource_execution.py",
    "sovereign_compute/prague_resource_worker.py",
    "sovereign_compute/prague_resources.py",
)
TEMPORAL_READER_FILES = (
    "cryptogenesis/certified_time.py",
    "cryptogenesis/node.py",
    "qualification/distributed_peer.py",
    "sovereign_compute/prague_temporal_execution.py",
    "sovereign_compute/prague_temporal_intent.py",
    "sovereign_compute/prague_temporal_worker.py",
)
DIRECT_TIMED_READER_FILES = ("qualification/direct_timed_round.py",)
AUTHENTICATED_STORAGE_READER_FILES = (
    "cryptogenesis/evm_storage.py",
    "cryptogenesis/evm_storage_tree.py",
    "sovereign_compute/prague_state_execution.py",
    "sovereign_compute/prague_state_intent.py",
    "sovereign_compute/prague_state_worker.py",
)
WALLET_HANDOFF_CODEC = "sovereign_compute/wallet_ethereum_codec.py"
WALLET_HANDOFF_BASE = "4566ef257d9a5c268d2f1ceaa0209896aed2e0c429e4bd5c07985dadfaffbf59"
WALLET_HANDOFF_EXTENDED = "b2f2660e0cebad013014be7716397ac52e0505e9e8e540dd78cf4c22ee4e7968"
WALLET_HANDOFF_CLOSURE = "83c2b76620f5d7879c9f7cc209680145fb86c1de6d98c2a2176feb8f810f1967"
CHARTERED_PAYOUT_PROFILE = "7acff857ed6230f2c0f71df7aad2d21311371967be0d33103b3958696b878004"
REPOSITORY_ADMISSION_READER_FILES = (
    "qualification/financial_continuity.py",
    "qualification/production_release.py",
    "qualification/repository_distribution.py",
    "qualification/repository_financial_admission.py",
    "qualification/testnet_prerelease.py",
)
RECEIPT_READER_CLOSURE = "97b9b2ed6da8afcab0a36aa4f942cac8d4e0257622a5c7460563e5648baa8b9e"
OBSERVED_RECEIPT_READER_CLOSURE = "5184b1404e5c50f54889ad44afe0db2b37105cc113abab5f5f960f5f8f63c561"
RETAINED_RELEASE_READER_CLOSURE = "3f0018f004a1a2adda76bf2f3050981c1d51413c2a681382b8da52acc275c1dd"
REPOSITORY_ADMISSION_READER_CLOSURE = "1ca68bec657ddddc350818110f50b817df98997d2a4c53b6addb4484ce68fdf1"
WIDE_READER_FILES = (
    RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES + AUTHENTICATED_STORAGE_READER_FILES
    + (WALLET_HANDOFF_CODEC, "sovereign_compute/native_jobs.py", "cryptogenesis/validator_compensation.py",
       "cryptogenesis/crypto.py", "cryptogenesis/economic_amount.py", "sovereign_compute/wide_economy.py",
       "sovereign_compute/proof_bundle.py")
)
FOUNDER_READER_FILES = WIDE_READER_FILES + (
    "cryptogenesis/governance.py", "qualification/round_transcript.py",
    "qualification/sustained_peer.py", "qualification/live_admission.py",
    "cryptogenesis/founder_authority.py", "cryptogenesis/sov_constitution.py",
    "cryptogenesis/financial_gate.py", "cryptogenesis/custody.py",
)
FEDERATION_READER_FILES = WIDE_READER_FILES + (
    "cryptogenesis/governance.py", "qualification/round_transcript.py", "qualification/sustained_peer.py",
    "cryptogenesis/codec.py", "cryptogenesis/peer_tls.py", "cryptogenesis/wallet.py",
    "qualification/live_peer.py", "qualification/native_history.py", "qualification/versioned_seals.py",
    "cryptogenesis/native_federation.py",
)
TRANSCENDENCE_STATE_PROFILE = "4d3c9268c2d7e038c6fb632eafc22a07e8c5c814d81a25574e39e6b2a6fb0594"
TRANSCENDENCE_STATE_CLOSURE = "0f692e0c774bead25a82572517ecdda808b90564305e048e914d59aa9a107fde"
TRANSCENDENCE_STATE_READER_FILES = FOUNDER_READER_FILES + (
    "qualification/native_history.py", "cryptogenesis/reserve_mandates.py",
    "cryptogenesis/founder_continuity.py", "cryptogenesis/pre_genesis_continuity.py",
    "cryptogenesis/codec.py", "cryptogenesis/peer_tls.py", "cryptogenesis/sdk.py", "cryptogenesis/wallet.py",
    "qualification/compact_native_certificate.py", "qualification/component_consensus.py",
    "qualification/component_topology.py", "qualification/component_transport.py", "qualification/live_peer.py",
    "qualification/peer_tls_fixture.py", "qualification/proof_components.py", "qualification/versioned_seals.py",
    "cryptogenesis/native_federation.py", "cryptogenesis/browser_access.py", "cryptogenesis/submission.py",
    "cryptogenesis/dynamic_sov_roster.py",
) + REPOSITORY_ADMISSION_READER_FILES
TRANSCENDENCE_DELIVERY_STATE_PROFILE = "4ffa9daf014d6c7d9aafd4a32f240ac91c1ee9dc4c54639b8533e92bd3a38fa6"
TRANSCENDENCE_DELIVERY_STATE_CLOSURE = "432315e5d0f9204b4ae7ef21fb7146cda72f26f423d38ac723846a76787d1d54"
TRANSCENDENCE_DELIVERY_STATE_FILES = TRANSCENDENCE_STATE_READER_FILES + (
    "cryptogenesis/dynamic_roster_policy.py",
    "cryptogenesis/monetary_activity.py",
    "qualification/repository_release_identity.py",
)
TRANSCENDENCE_CONTINUITY_STATE_PROFILE = "444d5d94db34da5a3a94b89002d0ec1337bb2c773b14d7cb82b61d82adcd08ea"
TRANSCENDENCE_CONTINUITY_STATE_CLOSURE = "5e714ec3a328742e6f0eb148f1d6b1ecc9e907f190e27cd3c5e640528c19052f"
TRANSCENDENCE_CONTINUITY_STATE_FILES = TRANSCENDENCE_DELIVERY_STATE_FILES + (
    "cryptogenesis/roster_funding.py", "qualification/native_signer.py",
)
TRANSCENDENCE_COMMITTEE_STATE_PROFILE = "07a1cc09373ab21b8ce9e27d7a17e729657f05920464e8e1291b99d593354893"
TRANSCENDENCE_COMMITTEE_STATE_CLOSURE = "ed54d1e9b767207d868b8dbe1d3b11dddb3ca3c053886cad08317ddf1d2abc10"
TRANSCENDENCE_COMMITTEE_STATE_FILES = TRANSCENDENCE_CONTINUITY_STATE_FILES + (
    "cryptogenesis/native_committee_handoff.py", "cryptogenesis/validator_registry.py",
)
TRANSCENDENCE_MANAGED_STATE_PROFILE = "dbf87e9855ce68bf77d249b811b63227ec5a67bb827071ea472515815c6306f5"
TRANSCENDENCE_MANAGED_STATE_CLOSURE = "6ed4ec06b372c213fe5d77f3d2566e29a5bf39a1e9d745506fdc4552a756b1b8"
TRANSCENDENCE_MANAGED_STATE_FILES = TRANSCENDENCE_COMMITTEE_STATE_FILES + (
    "cryptogenesis/validator_registry_governance.py",
)
TRANSCENDENCE_RUNTIME_STATE_PROFILE = "482f2dbd10584beb22a07ac4b22b32700c100d974c315b8e84719894cc99c401"
TRANSCENDENCE_RUNTIME_STATE_CLOSURE = "8c39b318c7c7e5bc462c9553be0ab7dbece8bd52f01c026241c640177b7b3224"
TRANSCENDENCE_INTAKE_STATE_PROFILE = "085f0c71e2ecc376e6c59fb7ecbe2187546725485ff34f339633e58e0347353c"
TRANSCENDENCE_INTAKE_STATE_CLOSURE = "3124ebda4bb12f94994d872a363beaff7c9ff305f24529f773d3b018c94b2d9d"
# The producer and intake selectors are unchanged. Only this distribution
# imports the new qualification module and requires the larger closure.
SUCCESSOR_DISTRIBUTION_SHA256 = "9ad3ed4bb1eb504582b2a1576b94a158aee2dde81cbe79d825574cbaaa851b05"
SUCCESSOR_QUALIFICATION_READER_FILES = ("qualification/successor_qualification.py",)
SUCCESSOR_QUALIFICATION_STATE_CLOSURE = "d3c1c5257bbbb12931cce93c2f80e6c302300978f97076729d403f75cd2227e8"
SUCCESSOR_DUTY_STATE_CLOSURE = "4bba83d60a6e0b0d965799dbcb3f094285612dc4052cb13c389a705d7f7d5d56"
RECONCILED_DISTRIBUTION_SHA256 = "ed01dfe0a6e4e6efe80e3cd2a5165038c5e48dac1bbad30b65cf9995fcbe3f67"
RECONCILED_STATE_CLOSURE = "a968596863453b1942a7267739ec986348f900b4416aad439ef803c5e724049b"
PREVIOUS_RECONCILED_STATE_CLOSURE = "ae8dc4bd0f74ede9bb5e2989e2c8da51337d7c694c00c20e9a0ecdd2a9283773"
TRANSCENDENCE_RUNTIME_STATE_FILES = TRANSCENDENCE_MANAGED_STATE_FILES + (
    "qualification/committee_test_transport.py", "qualification/component_operator.py",
    "qualification/remote_component_consensus.py",
)
# Expanded TEST recovery reads retained JSON with the unchanged storage adapter.
# Its 17-file selector identifies a family of fully pinned inventories.
EXPANDED_RECOVERY_STATE_PROFILE = "20b82d0fe06127eaa6a9d5771bc04a0e9d2b036e01c0726b3f0d817857910fc5"
EXPANDED_RECOVERY_STATE_CLOSURE = "595eaf56b4f900ed50f9e0aea18a215b40c664b45c3bd0733760536b5bb5a98d"
SUCCESSOR_RECEIPT_STATE_CLOSURE = "7352af752de76306d0796745a46e9b250e23cc028193706c664c3f7c21c45233"
COALESCED_DISCOVERY_STATE_CLOSURE = "13d42d625960fbe28133fe9ff9bbdc947384a101339c59bd6c513b42fbe20589"
CERTIFIED_RECOVERY_STATE_PROFILE = "83f29ba4f36ee977b4f1e72e9215324772e31e396ebb0e0b461bcf8007385224"
CERTIFIED_RECOVERY_STATE_CLOSURE = "7029ee3957036084e6937edc299426d1bfd3b19af161770984ef3acf9ad28e4a"
PROOF_INVENTORY_STATE_CLOSURE = "cdeb03d14a9d4930e8878b2bc4cc2380cc4c34675c6cf530bbe5ea8190af518e"
ADDRESS_RETRY_STATE_CLOSURE = "4f7d4297cf96a3cd524232282bc622f83af4c25dcc08645ba9bef2be95def333"
SUCCESSOR_ROSTER_READER_FILES = ("qualification/testnet_release_roster.py",)
SUCCESSOR_ROSTER_STATE_CLOSURE = "2c2397abb741ff467457d48be6af2af4fc9d4400a67ce8412f897ae16795b52d"
# v3.3.3: exact 89-file closure; the historical writer and earlier profiles are unchanged.
V333_STATE_CLOSURE = "faf85b2bea6c2d168f891d8f8f7444aaacf15acd607d40371d3ee2af0367ac88"
V333_OVERVIEW_STATE_CLOSURE = "fd2738578c4cbc57b250071fe40fe56a14958cb1f0c09c5252ac2d5ada8ab7c8"
SUCCESSION_READER_FILES = (
    "cryptogenesis/upgrade_review.py", "cryptogenesis/evolution_constitution.py",
    "cryptogenesis/evolution_transitions.py", "cryptogenesis/finality_construction.py", "sovereign_compute/wasm_memory.py",
)
SUCCESSION_STATE_PROFILE = "d1559f3685bca83719c7c5498e68a0789539fa2979773ba79ba1f8eb076e35f6"
SUCCESSION_STATE_CLOSURE = "a778d892576b339ac51a632a670b2c60ffce7666eb0105a3d674406afeeaa7dd"
PAIRED_STATE_CLOSURE = "4fd016bdedaa35767e70fd20312a1cd13edd76146f0c360c1b8f08a7435cf411"
ATOMIC_READER_FILES = ("cryptogenesis/atomic_continuity.py",)
ATOMIC_STATE_PROFILE = "5e2ae967071720c5e7f02675dfe2b40fb8188e324225fc100dce2ca9ea8a533c"
ATOMIC_STATE_CLOSURE = "6227067b38cfc6a81a7b64cf413b828d9f4ec8728d85b338ac9e753b5c2a7f57"
# PR 190 retains the same historical producer and checks the #189 merge lineage.
WALLET_REPAIR_STATE_CLOSURE = "ec1c270219e4e02383d386c4ae549301495d747a44042243252eaf95e2df3a09"
CHARTER_TEST_STATE_PROFILE = "aa3699dddfdccefe83221c6f4cd0adb02fd1f41543de5b4c284b9a82c9b3705a"
CHARTER_TEST_STATE_CLOSURE = "e3f2435f6e2c62d9be0c5416939749e5d30f560cc123d8af761a0b807e81cf60"
PANEL_TEST_STATE_PROFILE = "03676309109e8b1e9662a5b8062e1caf7a537b9d5c0a4e6c1186591f9fae7b7e"
ROSTER_TEST_STATE_CLOSURE = "485626727084931aa5ff956e9d637de3db6f43454772db6bf55bd30d382a1060"
PANEL_TEST_STATE_CLOSURE = "ae1b0de4beb0db72b161b5fbed1d7fb908b097fdbfaa086301e381b5b3cffd38"
SPAN_TEST_STATE_CLOSURE = "2872844b972690aac2839d892ceca9cfd2f8d53dd6bd8d083b7f741c0157f39a"
MACHINE_READER_FILES = (
    "cryptogenesis/continuity_machine.py",
    "sovereign_compute/isolated_vm.py",
    "sovereign_compute/runtime.py",
    "sovereign_compute/vm_worker.py",
)
MACHINE_TEST_STATE_CLOSURE = "c2c1a05583e97b466cd1554426c0ee665ba29642a239616677b95741f3b70d8c"
PROCEDURE_TEST_STATE_CLOSURE = "ca2a32da61baba9bcb3b657413f6526d3bb267950c4c3fbdbe088c29c168cedc"
# Same complete interpreter inventory as the opening-review domain reader.
OPENING_STATE_PROFILE = "217c6d7f0f992cc08e6c78fe37d8fb29fb0add1e385e5fc1091eb63ee60ab2d8"
CANDIDATE_STATE_CLOSURE = "74942c1117710e2962c68fd089b0c8aad8697ee2f46f7ead172c5798f2376d88"
MIXED_STATE_CLOSURE = "9465ab9352ac9e4d6a31434aa05b82724e5b18f633bdfae51f36db380bcf08a9"
STEWARDSHIP_STATE_CLOSURE = "e65dc328006142f73f42e99dc66c837c8668f8a471e25626df3bd182d3182327"
COMPLETE_STATE_CLOSURE = "486217c921788128d0bc54699f29135c194fb3ff94bbdbc83da2ec4b4e18a517"
RETAINED_STATE_CLOSURE = "d94ee6621d42587207053d8aad66d1f1cd7aa30317c985694b707c4b822b0e84"
SERIAL_STATE_CLOSURE = "642557ab0c51bc05d0db85ba63a9f2eeec826a2e040d791a4f615f2e54f2df30"
HANDOFF_STATE_CLOSURE = "48b6df711a6c9d49d37e7b8652966fd824b300d6e40323ea69b1c0b94e9aa663"
OPENING_STATE_CLOSURE = "355b60f60bc48ea55ba51ce0ade70d60a5ee80ae51556a3ef063fd60514b750c"
EXTENDED_READER_PROFILES = {
    OPENING_STATE_PROFILE: (
        {OPENING_STATE_CLOSURE, CANDIDATE_STATE_CLOSURE, HANDOFF_STATE_CLOSURE, SERIAL_STATE_CLOSURE, RETAINED_STATE_CLOSURE, COMPLETE_STATE_CLOSURE, STEWARDSHIP_STATE_CLOSURE, MIXED_STATE_CLOSURE},
        TRANSCENDENCE_RUNTIME_STATE_FILES + SUCCESSOR_QUALIFICATION_READER_FILES
        + SUCCESSOR_ROSTER_READER_FILES + SUCCESSION_READER_FILES + ATOMIC_READER_FILES
        + ("cryptogenesis/chartered_test.py", "cryptogenesis/panel_recovery_test.py",
           "cryptogenesis/chartered_procedure.py") + MACHINE_READER_FILES,
    ),
    PANEL_TEST_STATE_PROFILE: (
        {PANEL_TEST_STATE_CLOSURE, SPAN_TEST_STATE_CLOSURE, ROSTER_TEST_STATE_CLOSURE},
        TRANSCENDENCE_RUNTIME_STATE_FILES + SUCCESSOR_QUALIFICATION_READER_FILES
        + SUCCESSOR_ROSTER_READER_FILES + SUCCESSION_READER_FILES + ATOMIC_READER_FILES
        + ("cryptogenesis/chartered_test.py", "cryptogenesis/panel_recovery_test.py"),
    ),
    CHARTER_TEST_STATE_PROFILE: (
        {CHARTER_TEST_STATE_CLOSURE},
        TRANSCENDENCE_RUNTIME_STATE_FILES + SUCCESSOR_QUALIFICATION_READER_FILES
        + SUCCESSOR_ROSTER_READER_FILES + SUCCESSION_READER_FILES + ATOMIC_READER_FILES
        + ("cryptogenesis/chartered_test.py",),
    ),
    ATOMIC_STATE_PROFILE: (
        {ATOMIC_STATE_CLOSURE, WALLET_REPAIR_STATE_CLOSURE},
        TRANSCENDENCE_RUNTIME_STATE_FILES + SUCCESSOR_QUALIFICATION_READER_FILES
        + SUCCESSOR_ROSTER_READER_FILES + SUCCESSION_READER_FILES + ATOMIC_READER_FILES,
    ),
    SUCCESSION_STATE_PROFILE: (
        {SUCCESSION_STATE_CLOSURE, PAIRED_STATE_CLOSURE},
        TRANSCENDENCE_RUNTIME_STATE_FILES + SUCCESSOR_QUALIFICATION_READER_FILES
        + SUCCESSOR_ROSTER_READER_FILES + SUCCESSION_READER_FILES,
    ),
    CERTIFIED_RECOVERY_STATE_PROFILE: (
        {CERTIFIED_RECOVERY_STATE_CLOSURE, PROOF_INVENTORY_STATE_CLOSURE, ADDRESS_RETRY_STATE_CLOSURE},
        TRANSCENDENCE_RUNTIME_STATE_FILES + SUCCESSOR_QUALIFICATION_READER_FILES,
    ),
    EXPANDED_RECOVERY_STATE_PROFILE: (
        {EXPANDED_RECOVERY_STATE_CLOSURE, SUCCESSOR_RECEIPT_STATE_CLOSURE, COALESCED_DISCOVERY_STATE_CLOSURE},
        TRANSCENDENCE_RUNTIME_STATE_FILES + SUCCESSOR_QUALIFICATION_READER_FILES,
    ),
    TRANSCENDENCE_STATE_PROFILE: ({TRANSCENDENCE_STATE_CLOSURE}, TRANSCENDENCE_STATE_READER_FILES),
    TRANSCENDENCE_DELIVERY_STATE_PROFILE: (
        {TRANSCENDENCE_DELIVERY_STATE_CLOSURE}, TRANSCENDENCE_DELIVERY_STATE_FILES,
    ),
    TRANSCENDENCE_CONTINUITY_STATE_PROFILE: (
        {TRANSCENDENCE_CONTINUITY_STATE_CLOSURE}, TRANSCENDENCE_CONTINUITY_STATE_FILES,
    ),
    TRANSCENDENCE_COMMITTEE_STATE_PROFILE: (
        {TRANSCENDENCE_COMMITTEE_STATE_CLOSURE}, TRANSCENDENCE_COMMITTEE_STATE_FILES,
    ),
    TRANSCENDENCE_MANAGED_STATE_PROFILE: (
        {TRANSCENDENCE_MANAGED_STATE_CLOSURE}, TRANSCENDENCE_MANAGED_STATE_FILES,
    ),
    TRANSCENDENCE_RUNTIME_STATE_PROFILE: (
        {TRANSCENDENCE_RUNTIME_STATE_CLOSURE}, TRANSCENDENCE_RUNTIME_STATE_FILES,
    ),
    TRANSCENDENCE_INTAKE_STATE_PROFILE: (
        {TRANSCENDENCE_INTAKE_STATE_CLOSURE}, TRANSCENDENCE_RUNTIME_STATE_FILES,
    ),
    "b2cff3c99cd535af8fe8381fe4a37447a49a34635504477573bd7399bf4fb550": (
        {
            "cf33b3bd8d363002ae8cceba284429ad43a801bd7a5fe23a9024cee45b69f0a4",  # Permanent Founder Authority
            "c19fc2435d56031b968bed497f50df8d25a0821691df9e2687a837c0aec6990b",  # Constitutional transaction enrollment and prior certification
            "ebea1f7b06161f41d6a03e4cecf8fc9a692ee02fd9a15a40d0da07d39fb4fe7a",  # Founder-designated contingency recovery
        },
        FOUNDER_READER_FILES,
    ),
    "a336957d3abd375bde954a71d5b540c9ee2ba9718914dfebb3d64860cb4a0015": (
        {
            "d24f43c302d7742b9450952a16a054d325bf19d1218e30a972fced3d62984f2b",  # Independent checkpoint witnesses
            "b45a67a9c741ef69689119b4dba87a41982ed217cd13e92a733dda1a92ca145b",  # Individual authorization windows
        },
        FOUNDER_READER_FILES + ("qualification/native_history.py",),
    ),
    "f3cb4bd9fbef7de4dcbe222913e433e25c542103a65cfe62613554985bc03811": (
        {
            "70fd03f2b49cca3606b63b35049bd85710384328ea7b9b3f9c7f42ecfa584526",
            "3b8650e5fe5086bc8175506a68fbf3d5da365b7581817b4787c8d506c8269a5c",  # Wallet qualification fixture lifetime
        },
        FOUNDER_READER_FILES + ("qualification/native_history.py", "cryptogenesis/reserve_mandates.py"),
    ),
    "347481adfb168349fab4dddb25bc01e5a097399e0371de5573b98cdb41d9cb57": (
        {"f4699ad30d77367229b3278cbb548a560d5819858bb1f2522bef184cf225b9d2"},
        FOUNDER_READER_FILES + ("qualification/native_history.py", "cryptogenesis/reserve_mandates.py",
                                "cryptogenesis/founder_continuity.py", "cryptogenesis/pre_genesis_continuity.py"),
    ),
    "51b08c8542c478551accb33023d9af7cbfbe797b557bc456c31314c6f9ff0f0b": (
        {"a27ee869063ef2eda58ba3cce7a8dd0f06054f7e4f0183c95b2a2e409e6b2f4e"},  # Certified operational handoff
        FOUNDER_READER_FILES + ("qualification/native_history.py", "cryptogenesis/reserve_mandates.py"),
    ),
    "b20b3069883ab016cae9de704b10f02f7faf7b4603ed37b7886c1ae19d5eb8d3": (
        {
            "4eb7abbb1b2b197012bd3f8046d695dcd7a80428caf5246ebe720a13d26be84c",
            "06686cf16801cb048b9c620e7a420815e6254575fb2f5f84dc005900d60d3019",  # Wallet qualification fixture lifetime
            "a20862b8c9c29d7671a778859d13fe80f546bb38a49a4f80c9dc3e3befca337b",  # Post-expiry adjudication
        },
        FOUNDER_READER_FILES + ("qualification/native_history.py", "cryptogenesis/reserve_mandates.py",
                                "cryptogenesis/founder_continuity.py", "cryptogenesis/pre_genesis_continuity.py"),
    ),
    CHARTERED_PAYOUT_PROFILE: (
        {
            "37f7137970aaa31fe07bf3bacd2a60311edbe6dd506e75149e047d09f7d930ee",  # Chartered payout accounts
            "325b49b7d246c60d599e969d1a522d32aaddfb258945e97e86d0905ef597ad0a",  # Release before Genesis activation
        },
        FOUNDER_READER_FILES + ("qualification/native_history.py", "cryptogenesis/reserve_mandates.py",
                                "cryptogenesis/founder_continuity.py", "cryptogenesis/pre_genesis_continuity.py"),
    ),
    "099ed8b3dba1263f06cfa74326f8eb4e133236f3d03afda922407c1025566f27": ({"1261aaba993892617eceb29a5ae7c801a511aabb4ebaf4d6ebc29437e93ccb7d"}, RESOURCE_READER_FILES),  # 293d8145
    "d2d078197d11664ddcd691bb7c130f70e11354cf216fac79e1d51b3d72941d44": (
        {"37b593887fee41674a5456a7697211f9490f97206b9e8c0a66e280553718e645"}, RESOURCE_READER_FILES + TEMPORAL_READER_FILES,
    ),  # 195fe3f
    "8decd2ed29fee7a0e0ceec1447aa65d0eec56fd8cf97fdfcb5e47e2aa65a2c2e": (
        {"b1c3f5b122af458c9bb1677a8be8043ca444edfa641d051f22e26071d53c3384"},
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES,
    ),
    "430b8a185ddfe27d3f2df5be61d973c188807e2f4a40fa7c7082475b2d6a7e0c": (
        {"559bdc875f5543794a38cb4b3b952241001dce3cc2189309272c1524cd807ad2"},
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES,
    ),
    "f306f9b3957347c2ada4b6c29305244a9f4f686109a7dec7cec6c3ad402c47e5": (
        {
            "83461f34571c1381f3ade60688d66a3264ed337d9587bc0ed42057d91fc6d26f",
            "28eb5fc4fba5a7cfd567051989b881e1d9138147f1f6e63dbbc719efa9619081",  # bcf10a3, certified-time wallet preview
            "3619207115532c0768ff20be80fd9586583683c722ba2adb83b4d24f51adcfe7",  # Bounded public node state
            "1bbd3068b7c45c1988ceb92a870f87009dcd69addd3f0bc20f05864ca2859f84",  # Wallet preview at clock activation
        },
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES
        + AUTHENTICATED_STORAGE_READER_FILES,
    ),
    "a32b31a9fb93ef0040dc7785c452c1ad88ef8d1c47db4737f0306f681a8034d9": (
        {"e5261e8b8f178b5d6caa45c7035f96ffcc070bd0e47e26dcbcfa43be9a258454"},  # Temporal live admission at activation
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES
        + AUTHENTICATED_STORAGE_READER_FILES,
    ),
    "4566ef257d9a5c268d2f1ceaa0209896aed2e0c429e4bd5c07985dadfaffbf59": (
        {"20e2ec67d6dc7f9994fa85f5cdfd112c7a6bfec40c947ff4fb3a74b82937ff5d"},  # Archived Prague V2 and V3 verification
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES
        + AUTHENTICATED_STORAGE_READER_FILES,
    ),
    "1d80069f37f95fbecbea717191578455e2c1e05fb2d7b2607d856611b02027cd": (
        {"94b3b144dc15d6b70a8736dc4bfbf64d306b2404bbceae621192350c5df49768"},  # Live signer configuration handoff
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES
        + AUTHENTICATED_STORAGE_READER_FILES + (WALLET_HANDOFF_CODEC,),
    ),
    "fa8576d08337d65ace6b8acb8320df0aaed80e7f6edd3e5beb357de0c9d04bb4": (
        {"3054062be6c804182d4712ffe710ad374f23b673844458a93913257b248a7e73"},  # e9eff52, TEST compensation evolution
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES
        + AUTHENTICATED_STORAGE_READER_FILES + (WALLET_HANDOFF_CODEC, "sovereign_compute/native_jobs.py",
                                                  "cryptogenesis/validator_compensation.py"),
    ),
    "eaf2a77f5278908bfe9881ee7613eed9a796d73b04100c82ab770da6302dffbc": (
        {
            "902b708551aba6c5b26f6f31c7c9e5cc905b65c78a68ea2047c7ca8081f54112",  # Checked proposal reuse
            "ed8e2c4282910ca22d31a2eff6b3b48b43eb4ce571175aacb6a6c01ac67d0b16",  # Backup and QR wallet journey
        },
        RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES
        + AUTHENTICATED_STORAGE_READER_FILES + (WALLET_HANDOFF_CODEC, "sovereign_compute/native_jobs.py",
                                                  "cryptogenesis/validator_compensation.py"),
    ),
    "de1a0482669d2a3848e2533bf9589be7f2126e4e5b2fd90856bce8a03891d962": (
        {
            "fe1a706501ec2d46b0cf8bd11976a92e28745ecd34410288bf5033da55cbf310",  # Wide settlement
            "9a920b94bb98e98090aa77fbfa192f72faf56257b50091427d8bc447898c3cb2",  # SDK asset reconciliation
        },
        WIDE_READER_FILES,
    ),
    "519cc6ddc34c99b19e0f141afcff5c3480e72477a7861dedd8eb5e3665c3510a": (
        {"5b5fc60e1b5c6f0ab807132054646f80da91346ded7a18646bd8c1c1b458fa92"},
        WIDE_READER_FILES + ("cryptogenesis/governance.py", "qualification/round_transcript.py",
                             "qualification/sustained_peer.py"),
    ),
    "d63453c2e5ea99aaf2f03f24e7df0c5e6f0e4fabf2bbb90fb6df32638b767fa0": (
        {"77e83405dea682f85e8b9a725f27a06960a71446f5049e72171d6728757d7a62"},  # Certified founding boundary
        WIDE_READER_FILES + ("cryptogenesis/governance.py", "qualification/round_transcript.py",
                             "qualification/sustained_peer.py"),
    ),
    "eaed2ededf64fbd40b55566e1ec53639d6e50ce3c031c1f7090036398f85719d": (
        {"97c96e93e4ae7c745e1590963c8a58aef2538af3901788db02f3a71a7bf0bfa7"},  # Expanded TEST roster, explicit round envelopes and durable replay
        WIDE_READER_FILES + ("cryptogenesis/governance.py", "qualification/round_transcript.py",
                             "qualification/sustained_peer.py", "cryptogenesis/codec.py", "cryptogenesis/peer_tls.py",
                             "cryptogenesis/wallet.py", "qualification/live_peer.py", "qualification/native_history.py",
                             "qualification/versioned_seals.py"),
    ),
    "1c94c4517f8e3340a9c34a2f26bf75432eafedd4d2d718abb7776cb016c9cd64": (
        {"1b1296e82179a4f59926e72f9f0deb17bae39947ef25b7fc3036cd2dc8930395"},
        WIDE_READER_FILES + ("cryptogenesis/governance.py", "qualification/round_transcript.py",
                             "qualification/sustained_peer.py", "cryptogenesis/codec.py", "cryptogenesis/peer_tls.py",
                             "cryptogenesis/wallet.py", "qualification/live_peer.py", "qualification/native_history.py",
                             "qualification/versioned_seals.py"),
    ),
    "e640c8401dcb5475990f7a0df20a6496a91ff17343732ad7b924080ccaf69f30": (
        {"ea4390d635335e835969957e83e6d46a7abd9b0ea3d55ae58abea082de6e425e"},
        FEDERATION_READER_FILES,
    ),
    "af6828192d0235dc1f85fa22beffc6d08a9c2d3376c20e3ae8eb4b6af1550cd1": (
        {"6f38d9bf6ca50c42e4326edec0285d23f0a23c6b0267b12ff53f78fabc1d6a60"},
        FEDERATION_READER_FILES,
    ),
}


# Retain every original profile. Bind the new state reader to the complete
# opening inventory plus the EVM and worker sources it now depends on.
FORK_STATE_READER_FILES = (
    "sovereign_compute/forks.py", "sovereign_compute/fork_worker.py",
    "sovereign_compute/fork-requirements.txt", "sovereign_compute/ethereum_intent.py",
    "sovereign_compute/prague.py", "sovereign_compute/prague_worker.py",
    "sovereign_compute/evm_worker.py", "sovereign_compute/prague-requirements.txt",
    "sovereign_compute/evm.py",
)
FORK_STATE_PROFILE = "a93bfb50d0cb4344b7d3424612d0494d8c6770cc3c82079583f5fa9e878b9fde"
EXTENDED_READER_PROFILES[FORK_STATE_PROFILE] = (
    {"e6966f1c93e01d7555c84e9e6c144da812d6e7fb6dc2597e4da1fc64e80555eb"},
    EXTENDED_READER_PROFILES[OPENING_STATE_PROFILE][1] + FORK_STATE_READER_FILES,
)


# f0c03c59ffdbf035a77a8e2568f9bf6b50535bf7: exact source tree and installed
# wheel inventory agree on all 117 files. The original writer and all earlier
# profiles remain immutable, and the 111-file prefix alone is not enrolled.
V7_STATE_PROFILE = "5a6be1bc2c158f9af10d10340600a3fd002ea4c0708c7307edd93a02420f4bf3"
V7_STATE_CLOSURE = "abdf5b912b86daaf18361d91a33c63b01003eb50fcdea8c9c10ac22680605aed"
V7_STATE_READER_FILES = (
    "cryptogenesis/certified_fees.py",
    "sovereign_compute/capacity_policy_v6.py",
    "sovereign_compute/capacity_v6_execution.py",
    "sovereign_compute/capacity_v6_intent.py",
    "sovereign_compute/capacity_v6_worker.py",
    "sovereign_compute/capacity_v7_renewal.py",
)
EXTENDED_READER_PROFILES[V7_STATE_PROFILE] = (
    {V7_STATE_CLOSURE},
    EXTENDED_READER_PROFILES[FORK_STATE_PROFILE][1] + V7_STATE_READER_FILES,
)


# Combined reviewed TEST source ccaa0adb8ca5d40050af13ebc69a16a5f92a074b,
# tree 2d7a2b426e684434ed3f2e9af8c86a3d30909faf; exact 177-member closure.
# Additional package imports and runtime data bind the open TEST grant path;
# the immutable historical writer and all earlier profiles remain unchanged.
COMBINED_STATE_PROFILE = "ecf02d242d9d244649f3a01c4d7728917c2f2797d0711d3e8e489f5515db25d0"
COMBINED_STATE_CLOSURE = "a8c7ff30d7f571665142852babecf8c7167d3689f0b518a94aec527be1d79058"
# Exact finite decision scan successor; only distributed_peer.py changed,
# SHA-256 deed4cdeee4e1e843b30cdc7f77a51d81b81cf0e1324533823ed87da4e775b56.
FINITE_DECISION_STATE_CLOSURE = "97e4a20159699b78c10a81b904bc22377f8e7023667c304997d48759995d18f8"
# Exact wallet/RPC preview successor 94ed003183e397e70b427d92d77ca7b741020f13,
# tree 57847e8ec9209c80f8a5065050ef835edea89a6b. Earlier combined
# closure pins remain immutable; the previously implicit RPC import is
# independently bound for exact earlier and successor combined readers.
CAPACITY_WALLET_RPC_STATE_CLOSURE = "fb13203309ca35acdd122854a760b4c4730518775fc3a616dccaa01e918a0dd0"
CAPACITY_WALLET_RPC_SOURCE = "sovereign_compute/prague_rpc.py"
PRIOR_CAPACITY_WALLET_RPC_SHA256 = "20d2730df7c58966dbbd69860e511a31b5a234f70fbc418717279908d29b0731"
COMBINED_STATE_READER_FILES = (
    "cryptogenesis/_wallet_qrcode.py",
    "cryptogenesis/_winfile.py",
    "cryptogenesis/active_commissions.py",
    "cryptogenesis/archive.py",
    "cryptogenesis/backup.py",
    "cryptogenesis/commission_archive.py",
    "cryptogenesis/commission_index.py",
    "cryptogenesis/contribution_pool.py",
    "cryptogenesis/detached_signer.py",
    "cryptogenesis/enrollment_gateway.py",
    "cryptogenesis/extensions.py",
    "cryptogenesis/frontier_institution.py",
    "cryptogenesis/history_renewal.py",
    "cryptogenesis/ledger_adapter.py",
    "cryptogenesis/monetary_constitution.py",
    "cryptogenesis/necessity_decay_policy.py",
    "cryptogenesis/omega_reserve.py",
    "cryptogenesis/potential_research.py",
    "cryptogenesis/profile_progression.py",
    "cryptogenesis/sparse_store.py",
    "cryptogenesis/wallet_app.py",
    "cryptogenesis/wallet_enrollment.py",
    "cryptogenesis/wallet_evm_address.py",
    "cryptogenesis/wallet_local.py",
    "cryptogenesis/wallet_network.py",
    "cryptogenesis/wallet_sdk.py",
    "cryptogenesis/wallet_storage.py",
    "cryptogenesis/wallet_update.py",
    "cryptogenesis/wallet_web/index.html",
    "cryptogenesis/wallet_web/scan-qr.js",
    "cryptogenesis/wallet_web/wallet.css",
    "cryptogenesis/wallet_web/wallet.js",
    "qualification/observation_frontier/index.py",
    "qualification/observation_frontier/review.py",
    "qualification/verification_lab/aggregate.py",
    "qualification/verification_lab/disclosure.py",
    "qualification/verification_lab/group.py",
    "qualification/verification_lab/jobs.py",
    "sovereign_compute/agent.py",
    "sovereign_compute/assets.py",
    "sovereign_compute/contracts/multi_asset.wat",
    "sovereign_compute/contracts/omega_asset.wat",
    "sovereign_compute/contracts/open_collection.wat",
    "sovereign_compute/economic_delegation.py",
    "sovereign_compute/erc1820_predeploy.py",
    "sovereign_compute/frontier.py",
    "sovereign_compute/handoff.py",
    "sovereign_compute/job_workspace.py",
    "sovereign_compute/mission_tree.py",
    "sovereign_compute/native_frontier.py",
    "sovereign_compute/omega_arrangements.py",
    "sovereign_compute/omega_assets.py",
    "sovereign_compute/omega_capital.py",
    "sovereign_compute/omega_commerce.py",
    "sovereign_compute/omega_meter.py",
    "sovereign_compute/omega_protocol.py",
    "sovereign_compute/open_collections.py",
    "sovereign_compute/ordinary_job_archive.py",
    "sovereign_compute/service_order.py",
    "sovereign_compute/workflow.py",
)
EXTENDED_READER_PROFILES[COMBINED_STATE_PROFILE] = (
    {COMBINED_STATE_CLOSURE, FINITE_DECISION_STATE_CLOSURE},
    EXTENDED_READER_PROFILES[V7_STATE_PROFILE][1] + COMBINED_STATE_READER_FILES,
)


def verify_source(source, recorded, names, installed_root):
    installed = {name: sha256((installed_root / name).read_bytes()).hexdigest() for name in names}
    if source == HISTORICAL_PRODUCER:
        if sha256(canonical(recorded)).hexdigest() != HISTORICAL_FILES:
            raise ValueError("historical state producer source differs from the enrolled Git tree")
        reviewed = sha256(canonical(installed)).hexdigest()
        if reviewed in READER_PROFILES:
            return
        enrollment = EXTENDED_READER_PROFILES.get(reviewed)
        if enrollment is None:
            raise ValueError("installed state reader source differs from the enrolled replay profiles")
        expected, extras = enrollment
        if WALLET_HANDOFF_CODEC in extras and not (installed_root / WALLET_HANDOFF_CODEC).is_file():
            raise ValueError("installed state reader wallet handoff codec is missing")
        for name in extras:
            path = installed_root / name
            if not path.is_file():
                raise ValueError("installed state reader dependency closure differs from the enrolled replay profile")
            installed[name] = sha256(path.read_bytes()).hexdigest()
        if (reviewed == TRANSCENDENCE_INTAKE_STATE_PROFILE
                and installed["qualification/repository_distribution.py"] in
                    {SUCCESSOR_DISTRIBUTION_SHA256, RECONCILED_DISTRIBUTION_SHA256}):
            for name in SUCCESSOR_QUALIFICATION_READER_FILES:
                path = installed_root / name
                if not path.is_file():
                    raise ValueError("installed state reader dependency closure differs from the enrolled replay profile")
                installed[name] = sha256(path.read_bytes()).hexdigest()
            expected = ({SUCCESSOR_QUALIFICATION_STATE_CLOSURE, SUCCESSOR_DUTY_STATE_CLOSURE}
                                     if installed["qualification/repository_distribution.py"] == SUCCESSOR_DISTRIBUTION_SHA256
                                     else {RECONCILED_STATE_CLOSURE, PREVIOUS_RECONCILED_STATE_CLOSURE})
        closure = sha256(canonical(installed)).hexdigest()
        if reviewed == PANEL_TEST_STATE_PROFILE and closure not in expected:
            # Keep the exact pre-interpreter inventories valid for historical replay.
            name = "cryptogenesis/chartered_procedure.py"
            path = installed_root / name
            if not path.is_file():
                raise ValueError("installed state reader dependency closure differs from the enrolled replay profile")
            installed[name] = sha256(path.read_bytes()).hexdigest()
            closure = sha256(canonical(installed)).hexdigest()
            expected = {PROCEDURE_TEST_STATE_CLOSURE}
            if closure not in expected:
                for name in MACHINE_READER_FILES:
                    path = installed_root / name
                    if not path.is_file():
                        raise ValueError("installed state reader dependency closure differs from the enrolled replay profile")
                    installed[name] = sha256(path.read_bytes()).hexdigest()
                closure = sha256(canonical(installed)).hexdigest()
                expected = {MACHINE_TEST_STATE_CLOSURE}
        if reviewed == CERTIFIED_RECOVERY_STATE_PROFILE and closure not in expected:
            # The successor's prerelease gate requires the complete job roster.
            for name in SUCCESSOR_ROSTER_READER_FILES:
                path = installed_root / name
                if not path.is_file():
                    raise ValueError("installed state reader dependency closure differs from its enrolled replay profile")
                installed[name] = sha256(path.read_bytes()).hexdigest()
            closure = sha256(canonical(installed)).hexdigest()
            expected = {SUCCESSOR_ROSTER_STATE_CLOSURE, V333_STATE_CLOSURE, V333_OVERVIEW_STATE_CLOSURE}
        if reviewed == WALLET_HANDOFF_BASE and closure == WALLET_HANDOFF_EXTENDED:
            codec = installed_root / WALLET_HANDOFF_CODEC
            if not codec.is_file():
                raise ValueError("installed state reader wallet handoff codec is missing")
            installed[WALLET_HANDOFF_CODEC] = sha256(codec.read_bytes()).hexdigest()
            closure = sha256(canonical(installed)).hexdigest()
            expected = {WALLET_HANDOFF_CLOSURE}
        if reviewed == CHARTERED_PAYOUT_PROFILE and closure not in expected:
            if all((installed_root / name).is_file() for name in REPOSITORY_ADMISSION_READER_FILES):
                installed.update({name: sha256((installed_root / name).read_bytes()).hexdigest()
                                  for name in REPOSITORY_ADMISSION_READER_FILES})
                # All these readers require all five admission modules in the full 60-file inventory.
                if sha256(canonical(installed)).hexdigest() in (
                        REPOSITORY_ADMISSION_READER_CLOSURE, RECEIPT_READER_CLOSURE,
                        OBSERVED_RECEIPT_READER_CLOSURE, RETAINED_RELEASE_READER_CLOSURE):
                    return
        if reviewed == COMBINED_STATE_PROFILE:
            path = installed_root / CAPACITY_WALLET_RPC_SOURCE
            if not path.is_file():
                raise ValueError("installed state reader dependency closure differs from its enrolled replay profile")
            installed[CAPACITY_WALLET_RPC_SOURCE] = sha256(path.read_bytes()).hexdigest()
            if closure in expected:
                if installed[CAPACITY_WALLET_RPC_SOURCE] != PRIOR_CAPACITY_WALLET_RPC_SHA256:
                    raise ValueError("installed state reader dependency closure differs from its enrolled replay profile")
            else:
                closure = sha256(canonical(installed)).hexdigest()
                expected = {CAPACITY_WALLET_RPC_STATE_CLOSURE}
        if closure not in expected:
            raise ValueError("installed state reader dependency closure differs from its enrolled replay profile")
    elif recorded != installed:
        raise ValueError("installed writer source differs")
