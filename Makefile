PYTHON ?= python3
TESTNET_DIR ?= runs/operator
RUN_DIR ?= runs/catastrophe
REGEN_DIR ?= runs/regeneration
HISTORY_DIR ?= runs/history
HISTORY_ARCHIVE ?= $(REGEN_DIR)/elliptic-curve--lattice/public/ledger.jsonl
POLICY_DIGEST ?=
MINIMUM_HEIGHT ?= 1
AT_UNIX ?=
PREVIOUS ?=
FRONTIER_STATE ?= runs/frontier-research
PORT ?= 8788

.PHONY: bootstrap test testnet catastrophe verify benchmark research integration release regeneration         history-demo verify-history adversarial

bootstrap:
	$(PYTHON) -m cryptogenesis doctor

test:
	$(PYTHON) -m unittest discover -v

testnet:
	test -f "$(TESTNET_DIR)/genesis.json" || $(PYTHON) -m cryptogenesis init --directory "$(TESTNET_DIR)"
	$(PYTHON) -m cryptogenesis.operator --directory "$(TESTNET_DIR)" --start-network --faucet-account alice --port "$(PORT)" 		--regeneration-report "$(REGEN_DIR)/public-summary.json"

catastrophe:
	$(PYTHON) -m cryptogenesis.catastrophe --directory "$(RUN_DIR)"

verify:
	$(PYTHON) -m cryptogenesis.catastrophe --directory "$(RUN_DIR)" --verify-only

benchmark:
	$(PYTHON) -m cryptogenesis.benchmark

regeneration:
	$(PYTHON) -m cryptogenesis.regeneration --directory "$(REGEN_DIR)"

history-demo:
	$(PYTHON) -m cryptogenesis.history demo "$(HISTORY_ARCHIVE)" --output "$(HISTORY_DIR)"

verify-history:
	@test -n "$(POLICY_DIGEST)" || { printf '%s\n' 'Set POLICY_DIGEST to the independently trusted witness-policy digest.' >&2; exit 2; }
	$(PYTHON) -m cryptogenesis.history verify "$(HISTORY_ARCHIVE)" --policy "$(HISTORY_DIR)/policy.json" 		--policy-digest "$(POLICY_DIGEST)" --checkpoint "$(HISTORY_DIR)/checkpoint.json" --minimum-height "$(MINIMUM_HEIGHT)" \
		$(if $(AT_UNIX),--at-unix "$(AT_UNIX)") $(if $(PREVIOUS),--previous "$(PREVIOUS)")

adversarial:
	$(PYTHON) -m cryptogenesis modelcheck
	$(PYTHON) -m cryptogenesis.regenesis_model --output runs/regenesis-model.json
	$(PYTHON) -m unittest tests.test_ledger tests.test_node_security tests.test_survivor_retirement \
		tests.test_reserve_protocol tests.test_detached_governance -v

research: sovereign-research
	$(PYTHON) -m cryptogenesis.archive_research "$(RUN_DIR)/elliptic-curve/public/ledger.jsonl" --checkpoint "$(RUN_DIR)/elliptic-curve/public/checkpoint.json" --output runs/research
	$(PYTHON) -m cryptogenesis.frontier_research --archive "$(RUN_DIR)/elliptic-curve/public/ledger.jsonl" 		--checkpoint "$(RUN_DIR)/elliptic-curve/public/checkpoint.json" --state "$(FRONTIER_STATE)" 		--frontier-source "$(if $(FRONTIER_SOURCE),$(FRONTIER_SOURCE),$(FRONTIER_CHECKOUT))"

integration:
	$(PYTHON) -m cryptogenesis.git_approval

release:
	$(PYTHON) -m cryptogenesis.release

MULTIHOST_DIR ?= runs/multihost
SSH_IDENTITY ?=

.PHONY: testnet-multihost
testnet-multihost:
	@test -n "$(SSH_IDENTITY)" || { printf '%s\n' 'Set SSH_IDENTITY to the private OpenSSH coordinator key path.' >&2; exit 2; }
	$(PYTHON) -m cryptogenesis.multihost tunnel --directory "$(MULTIHOST_DIR)" --identity "$(SSH_IDENTITY)"

QUANTUM_DIR ?= runs/quantum-catastrophe
PQ_ARCHIVES ?= runs/pq-submissions
PQ_OUTPUT ?= runs/pq-qualification.json
PQ_DOCKER_IMAGE ?=
SQISIGN_OUTPUT ?= runs/sqisign-evidence.json
SQISIGN_CMAKE_ROOT ?=
MEMBERSHIP_DIR ?= runs/membership-qualification
CUSTODY_DIR ?= runs/custody-qualification
SOVEREIGN_TRUST ?= runs/sovereign-trust
PUBLIC_SITE ?= runs/public-explorer
IMAGE_OUTPUT ?= dist/sovereign-validator.oci.tar.gz

.PHONY: quantum-catastrophe pq-reserve consensus-qualification custody-qualification witness-renewal public-explorer validator-image

quantum-catastrophe:
	$(PYTHON) -m cryptogenesis.sovereign_portfolio --output "$(QUANTUM_DIR)-portfolio.json"
	$(PYTHON) -m cryptogenesis.quantum_catastrophe --directory "$(QUANTUM_DIR)"
	$(PYTHON) -m cryptogenesis.quantum_catastrophe --directory "$(QUANTUM_DIR)" --verify-only
	$(PYTHON) -m cryptogenesis.portfolio_dependencies --archive "$(QUANTUM_DIR)/hash-based/ledger.jsonl" --height 1 --height 9 --height 11 --output "$(QUANTUM_DIR)-dependencies.json"

pq-reserve:
	$(PYTHON) -m qualification.fetch_pq "$(PQ_ARCHIVES)"
	$(PYTHON) -m cryptogenesis.sovereign_pq --archives "$(PQ_ARCHIVES)" --output "$(PQ_OUTPUT)" \
		$(if $(PQ_DOCKER_IMAGE),--docker-image "$(PQ_DOCKER_IMAGE)")
	$(PYTHON) -m qualification.sqisign --fetch --archive "$(PQ_ARCHIVES)/sqisign.zip" --output "$(SQISIGN_OUTPUT)" \
		$(if $(PQ_DOCKER_IMAGE),--docker-image "$(PQ_DOCKER_IMAGE)") $(if $(SQISIGN_CMAKE_ROOT),--cmake-root "$(SQISIGN_CMAKE_ROOT)")

.PHONY: membership-qualification
membership-qualification:
	$(PYTHON) -m cryptogenesis.membership_qualification --directory "$(MEMBERSHIP_DIR)"
	$(PYTHON) -m unittest -v tests.test_membership_network

consensus-qualification:
	$(PYTHON) -m qualification.consensus_gate

custody-qualification:
	$(PYTHON) -m cryptogenesis.custody_drill --output "$(CUSTODY_DIR)/report.json" --archive "$(CUSTODY_DIR)/ledger.jsonl"
	$(PYTHON) -m cryptogenesis.oci_approval exercise --output "$(CUSTODY_DIR)/oci.json"
	CRYPTOGENESIS_REQUIRE_SOFTHSM=1 $(PYTHON) -m unittest -v tests.test_pkcs11

witness-renewal:
	$(PYTHON) -m cryptogenesis.history_renewal demo "$(HISTORY_ARCHIVE)" --output "$(SOVEREIGN_TRUST)"

public-explorer:
	$(PYTHON) -m cryptogenesis.public_explorer "$(HISTORY_ARCHIVE)" --trust-state "$(SOVEREIGN_TRUST)/protected" --output "$(PUBLIC_SITE)"

validator-image:
	sh deploy/build-validator-image.sh "$(IMAGE_OUTPUT)"

SOVEREIGN_RESEARCH ?= runs/sovereign-research
FRONTIER_CHECKOUT ?= runs/frontier-upstream

.PHONY: sovereign-research
sovereign-research:
	$(PYTHON) -m qualification.frontier_checkout "$(if $(FRONTIER_SOURCE),$(FRONTIER_SOURCE),$(FRONTIER_CHECKOUT))"
	$(PYTHON) -m qualification.research_pair --archive "$(RUN_DIR)/elliptic-curve/public/ledger.jsonl" --checkpoint "$(RUN_DIR)/elliptic-curve/public/checkpoint.json" --state "$(SOVEREIGN_RESEARCH)" --frontier-source "$(if $(FRONTIER_SOURCE),$(FRONTIER_SOURCE),$(FRONTIER_CHECKOUT))"

.PHONY: pq-only
pq-only:
	$(PYTHON) -m qualification.pq_only_gate --directory "$(if $(PQ_NETWORK_DIR),$(PQ_NETWORK_DIR),runs/pq-only)"

THREAT_ARCHIVE ?= runs/pq-only/public/ledger.jsonl
THREAT_ACCOUNT ?= alice
TRANSCENDENCE_OUTPUT ?= runs/transcendence-qualification
FRONTIER_EVENT_OUTPUT ?= runs/frontier-event-001
ROUND_TRANSCRIPT_OUTPUT ?= runs/round-transcript.json

.PHONY: threat-graph policy-foundry adaptive-resilience frontier-event round-handover round-transcript
threat-graph policy-foundry:
	@test -n "$(THREAT_CHAIN_ID)" && test -n "$(THREAT_TIP)" || { printf '%s\n' 'Set THREAT_CHAIN_ID and THREAT_TIP to the independently trusted commitments.' >&2; exit 2; }
	$(PYTHON) -m cryptogenesis.$(subst -,_,$@) --archive "$(THREAT_ARCHIVE)" --account "$(THREAT_ACCOUNT)" --chain-id "$(THREAT_CHAIN_ID)" --tip "$(THREAT_TIP)"

adaptive-resilience:
	$(PYTHON) -m qualification.transcendence_gate --pq-directory "$(if $(PQ_NETWORK_DIR),$(PQ_NETWORK_DIR),runs/pq-only)" --output "$(TRANSCENDENCE_OUTPUT)"

frontier-event:
	$(PYTHON) -m qualification.frontier_event --pq-directory "$(if $(PQ_NETWORK_DIR),$(PQ_NETWORK_DIR),runs/pq-only)" --output "$(FRONTIER_EVENT_OUTPUT)"

round-handover:
	$(PYTHON) -m cryptogenesis.round_handover

round-transcript:
	$(PYTHON) -m qualification.round_transcript --output "$(ROUND_TRANSCRIPT_OUTPUT)"
	$(PYTHON) -m qualification.round_transcript --verify "$(ROUND_TRANSCRIPT_OUTPUT)"

CONTINUUM_PQ_DIR ?= runs/prepared-pq
CONTINUUM_RETIRED_FAMILY ?= lattice
CONTINUUM_VALIDATORS ?= 4
CONTINUUM_SQISIGN_ARCHIVE ?= $(PQ_ARCHIVES)/sqisign.zip
CONTINUUM_FAEST_ARCHIVE ?= $(PQ_ARCHIVES)/faest.zip
CONTINUUM_SECOND_FAMILY ?=
CONTINUUM_ROUNDS_DIR ?= runs/distributed-round
CONTINUUM_CHAINED_DIR ?= runs/chained-round

.PHONY: pq-regeneration pq-restoration distributed-round chained-round unified-campaign
pq-regeneration:
	$(PYTHON) -m qualification.pq_regeneration --sqisign-archive "$(CONTINUUM_SQISIGN_ARCHIVE)" \
		--retire "$(CONTINUUM_RETIRED_FAMILY)" --validators "$(CONTINUUM_VALIDATORS)" \
		--output "$(CONTINUUM_PQ_DIR)" $(if $(SQISIGN_CMAKE_ROOT),--cmake-root "$(SQISIGN_CMAKE_ROOT)")

distributed-round:
	$(PYTHON) -m qualification.distributed_round --output "$(CONTINUUM_ROUNDS_DIR)"

pq-restoration:
	$(PYTHON) -m qualification.pq_restoration --sqisign-archive "$(CONTINUUM_SQISIGN_ARCHIVE)" \
		--faest-archive "$(CONTINUUM_FAEST_ARCHIVE)" --first "$(CONTINUUM_RETIRED_FAMILY)" \
		--validators "$(CONTINUUM_VALIDATORS)" --output "$(CONTINUUM_PQ_DIR)" \
		$(if $(CONTINUUM_SECOND_FAMILY),--second "$(CONTINUUM_SECOND_FAMILY)") \
		$(if $(SQISIGN_CMAKE_ROOT),--cmake-root "$(SQISIGN_CMAKE_ROOT)")

chained-round:
	$(PYTHON) -m qualification.chained_round --output "$(CONTINUUM_CHAINED_DIR)"

unified-campaign:
	$(PYTHON) -m qualification.unified_campaign --sqisign-archive "$(CONTINUUM_SQISIGN_ARCHIVE)" \
		--faest-archive "$(CONTINUUM_FAEST_ARCHIVE)" --first "$(CONTINUUM_RETIRED_FAMILY)" \
		--validators "$(CONTINUUM_VALIDATORS)" --output "$(CONTINUUM_PQ_DIR)" \
		$(if $(CONTINUUM_SECOND_FAMILY),--second "$(CONTINUUM_SECOND_FAMILY)") \
		$(if $(SQISIGN_CMAKE_ROOT),--cmake-root "$(SQISIGN_CMAKE_ROOT)")

.PHONY: validator-binary verify-legacy
validator-binary:
	$(PYTHON) -m qualification.build_validator --output "$(if $(NODE_OUTPUT),$(NODE_OUTPUT),dist/sovereign-validator)"

verify-legacy:
	$(PYTHON) -m cryptogenesis.historical_compat

include qualification/comet.mk
