PYTHON ?= python3

.PHONY: bootstrap test testnet catastrophe verify benchmark research integration release

bootstrap:
	$(PYTHON) -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ required"'
	$(PYTHON) -c 'from cryptogenesis import crypto; public, private = crypto.generate(); assert crypto.verify(public, b"GENESIS bootstrap", crypto.sign(private, b"GENESIS bootstrap", crypto.ALGORITHMS))'

test:
	$(PYTHON) -m unittest discover -s tests -v

testnet:
	$(PYTHON) -m cryptogenesis.testnet

catastrophe:
	$(PYTHON) -m cryptogenesis.survival

verify:
	$(PYTHON) -m cryptogenesis.verify

benchmark:
	$(PYTHON) -m scripts.benchmark --chain --output .genesis/benchmark.json

research:
	$(PYTHON) -m cryptogenesis.research --state .genesis/research-state.json

integration:
	$(PYTHON) -m cryptogenesis.git_approval --output .genesis/git-approval.json

release:
	$(PYTHON) -m scripts.release
