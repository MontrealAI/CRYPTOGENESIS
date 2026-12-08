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
WIDE_READER_FILES = (
    RESOURCE_READER_FILES + TEMPORAL_READER_FILES + DIRECT_TIMED_READER_FILES + AUTHENTICATED_STORAGE_READER_FILES
    + (WALLET_HANDOFF_CODEC, "sovereign_compute/native_jobs.py", "cryptogenesis/validator_compensation.py",
       "cryptogenesis/crypto.py", "cryptogenesis/economic_amount.py", "sovereign_compute/wide_economy.py",
       "sovereign_compute/proof_bundle.py")
)
FEDERATION_READER_FILES = WIDE_READER_FILES + (
    "cryptogenesis/governance.py", "qualification/round_transcript.py", "qualification/sustained_peer.py",
    "cryptogenesis/codec.py", "cryptogenesis/peer_tls.py", "cryptogenesis/wallet.py",
    "qualification/live_peer.py", "qualification/native_history.py", "qualification/versioned_seals.py",
    "cryptogenesis/native_federation.py",
)
EXTENDED_READER_PROFILES = {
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
            installed[name] = sha256((installed_root / name).read_bytes()).hexdigest()
        closure = sha256(canonical(installed)).hexdigest()
        if reviewed == WALLET_HANDOFF_BASE and closure == WALLET_HANDOFF_EXTENDED:
            codec = installed_root / WALLET_HANDOFF_CODEC
            if not codec.is_file():
                raise ValueError("installed state reader wallet handoff codec is missing")
            installed[WALLET_HANDOFF_CODEC] = sha256(codec.read_bytes()).hexdigest()
            closure = sha256(canonical(installed)).hexdigest()
            expected = {WALLET_HANDOFF_CLOSURE}
        if closure not in expected:
            raise ValueError("installed state reader dependency closure differs from its enrolled replay profile")
    elif recorded != installed:
        raise ValueError("installed writer source differs")
