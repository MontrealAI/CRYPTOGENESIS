PYTHON ?= python3
TESTNET_DIR ?= runs/operator
RUN_DIR ?= runs/catastrophe
PORT ?= 8788

.PHONY: bootstrap test testnet catastrophe verify benchmark research integration release

bootstrap:
	$(PYTHON) -m cryptogenesis doctor

test:
	$(PYTHON) -m unittest discover -v

testnet:
	test -f "$(TESTNET_DIR)/genesis.json" || $(PYTHON) -m cryptogenesis init --directory "$(TESTNET_DIR)"
	$(PYTHON) -m cryptogenesis.operator --directory "$(TESTNET_DIR)" --start-network --faucet-account alice --port "$(PORT)"

catastrophe:
	$(PYTHON) -m cryptogenesis.catastrophe --directory "$(RUN_DIR)"

verify:
	$(PYTHON) -m cryptogenesis.catastrophe --directory "$(RUN_DIR)" --verify-only

benchmark:
	$(PYTHON) -m cryptogenesis.benchmark

research:
	$(PYTHON) -m cryptogenesis.archive_research "$(RUN_DIR)/elliptic-curve/public/ledger.jsonl" --checkpoint "$(RUN_DIR)/elliptic-curve/public/checkpoint.json" --output runs/research

integration:
	$(PYTHON) -m cryptogenesis.git_approval

release:
	$(PYTHON) -m cryptogenesis.release
