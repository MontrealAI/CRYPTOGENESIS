COMET_BUILD_DIR ?= dist/comet-orderer
COMET_RUN_ROOT ?= runs/comet-orderer
COMET_VALIDATORS ?= 4 7

.PHONY: comet-qualification
comet-qualification:
	@set -eu; \
	case " $(COMET_VALIDATORS) " in \
	  " 4 "|" 7 "|" 4 7 ") ;; \
	  *) printf '%s\n' 'Set COMET_VALIDATORS to 4, 7, or 4 7.' >&2; exit 2 ;; \
	esac; \
	if [ ! -e "$(COMET_BUILD_DIR)" ]; then \
	  mkdir -p "$(dir $(COMET_BUILD_DIR))"; \
	  sh qualification/build_comet_orderer.sh "$(COMET_BUILD_DIR)"; \
	fi; \
	(cd "$(COMET_BUILD_DIR)" && sha256sum --check SHA256SUMS); \
	for count in $(COMET_VALIDATORS); do \
	  $(PYTHON) -m qualification.comet_gate \
	    --go "$(COMET_BUILD_DIR)/go/bin/go" --cometbft "$(COMET_BUILD_DIR)/cometbft" \
	    --helper "$(COMET_BUILD_DIR)/bridge-helper" \
	    --directory "$(COMET_RUN_ROOT)/$$count" --validators "$$count"; \
	done
