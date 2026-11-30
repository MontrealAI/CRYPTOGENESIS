// Command bridge-helper creates a disposable CometBFT orderer and verifies its
// native, pinned-genesis ML-DSA-65 finality proofs.
package main

import (
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"

	cfg "github.com/cometbft/cometbft/config"
	"github.com/cometbft/cometbft/crypto/mldsa65"
	cmtjson "github.com/cometbft/cometbft/libs/json"
	"github.com/cometbft/cometbft/p2p"
	"github.com/cometbft/cometbft/privval"
	rpctypes "github.com/cometbft/cometbft/rpc/core/types"
	"github.com/cometbft/cometbft/types"
)

const (
	genesisLimit = 200 << 10
	proofLimit   = 4 << 20
)

func portList(value string) ([]int, error) {
	items := strings.Split(value, ",")
	if len(items) != 4 && len(items) != 7 {
		return nil, errors.New("expected four or seven ports")
	}
	ports := make([]int, len(items))
	for index, item := range items {
		port, err := strconv.Atoi(item)
		if err != nil || port < 1024 || port > 65535 || strconv.Itoa(port) != item {
			return nil, errors.New("invalid unprivileged TCP port")
		}
		ports[index] = port
	}
	return ports, nil
}

func loopback(port int) string {
	return net.JoinHostPort("127.0.0.1", strconv.Itoa(port))
}

func initNetwork(directory, rpcCSV, p2pCSV string) error {
	rpcPorts, err := portList(rpcCSV)
	if err != nil {
		return err
	}
	p2pPorts, err := portList(p2pCSV)
	if err != nil {
		return err
	}
	if len(rpcPorts) != len(p2pPorts) {
		return errors.New("RPC and P2P port counts differ")
	}
	seen := make(map[int]bool, len(rpcPorts)+len(p2pPorts))
	for _, port := range append(rpcPorts, p2pPorts...) {
		if seen[port] {
			return errors.New("all requested ports must be distinct")
		}
		seen[port] = true
	}

	directory, err = filepath.Abs(directory)
	if err != nil {
		return err
	}
	if err := os.Mkdir(directory, 0o700); err != nil {
		return err
	}
	var id [12]byte
	if _, err := rand.Read(id[:]); err != nil {
		return err
	}
	params := types.DefaultConsensusParams()
	params.Validator.PubKeyTypes = []string{mldsa65.KeyType}
	params.Block.MaxBytes = 1 << 20
	genesis := types.GenesisDoc{
		ChainID: "cg-orderer-" + hex.EncodeToString(id[:]), GenesisTime: time.Now().UTC(),
		InitialHeight: 1, ConsensusParams: params,
	}
	configs := make([]*cfg.Config, len(rpcPorts))
	peers := make([]string, len(configs))
	for index := range configs {
		moniker := fmt.Sprintf("node%d", index)
		home := filepath.Join(directory, moniker)
		for _, subdir := range []string{home, filepath.Join(home, "config"), filepath.Join(home, "data")} {
			if err := os.Mkdir(subdir, 0o700); err != nil {
				return err
			}
		}
		config := cfg.DefaultConfig().SetRoot(home)
		configs[index] = config
		config.Moniker = moniker
		config.ProxyApp = "noop"
		config.RPC.ListenAddress = "tcp://" + loopback(rpcPorts[index])
		config.P2P.ListenAddress = "tcp://" + loopback(p2pPorts[index])
		config.P2P.AddrBookStrict = false
		config.P2P.AllowDuplicateIP = true
		config.P2P.PexReactor = false
		config.P2P.PersistentPeersMaxDialPeriod = time.Second
		config.Consensus.TimeoutPropose = 1200 * time.Millisecond
		config.Consensus.TimeoutPrevote = 500 * time.Millisecond
		config.Consensus.TimeoutPrecommit = 500 * time.Millisecond
		config.Consensus.TimeoutCommit = 600 * time.Millisecond
		config.Consensus.CreateEmptyBlocks = true
		config.Consensus.CreateEmptyBlocksInterval = 0

		nodeKey, err := p2p.LoadOrGenNodeKey(config.NodeKeyFile())
		if err != nil {
			return err
		}
		peers[index] = string(nodeKey.ID()) + "@" + loopback(p2pPorts[index])

		private, err := mldsa65.GenPrivKey()
		if err != nil {
			return err
		}
		pv := privval.NewFilePV(private, config.PrivValidatorKeyFile(), config.PrivValidatorStateFile())
		pv.Save()
		key := private.PubKey()
		genesis.Validators = append(genesis.Validators, types.GenesisValidator{
			Address: key.Address(), PubKey: key, Power: 1, Name: moniker,
		})
	}
	if err := genesis.ValidateAndComplete(); err != nil {
		return err
	}
	for index, config := range configs {
		other := append([]string(nil), peers[:index]...)
		config.P2P.PersistentPeers = strings.Join(append(other, peers[index+1:]...), ",")
		if err := config.ValidateBasic(); err != nil {
			return err
		}
		cfg.WriteConfigFile(filepath.Join(config.RootDir, "config", "config.toml"), config)
		if err := genesis.SaveAs(config.GenesisFile()); err != nil {
			return err
		}
	}
	return nil
}

type proof struct {
	Block  json.RawMessage `json:"block"`
	Commit json.RawMessage `json:"commit"`
}

type receipt struct {
	Height         int64    `json:"height"`
	Hash           string   `json:"hash"`
	Parent         string   `json:"parent"`
	Proposer       string   `json:"proposer"`
	ChainID        string   `json:"chain_id"`
	KeyType        string   `json:"key_type"`
	SignatureBytes int      `json:"signature_bytes"`
	Votes          int      `json:"votes"`
	Transactions   [][]byte `json:"transactions"`
}

func readBounded(path string, limit int64) ([]byte, error) {
	// Read only ordinary local proof files. Nonblocking/no-follow also
	// prevents FIFO or symlink substitution at the final path component.
	file, err := os.OpenFile(path, os.O_RDONLY|syscall.O_NONBLOCK|syscall.O_NOFOLLOW, 0)
	if err != nil {
		return nil, err
	}
	defer file.Close()
	info, err := file.Stat()
	if err != nil || !info.Mode().IsRegular() || info.Size() > limit {
		return nil, errors.New("expected a bounded regular input file")
	}
	body, err := io.ReadAll(io.LimitReader(file, limit+1))
	if err != nil {
		return nil, err
	}
	if len(body) > int(limit) {
		return nil, errors.New("file exceeds the input limit")
	}
	return body, nil
}

func loadGenesis(path, pin string) (*types.GenesisDoc, *types.ValidatorSet, error) {
	body, err := readBounded(path, genesisLimit)
	if err != nil {
		return nil, nil, err
	}
	hash := sha256.Sum256(body)
	if pin != hex.EncodeToString(hash[:]) {
		return nil, nil, errors.New("orderer genesis does not match the SHA-256 pin")
	}
	genesis, err := types.GenesisDocFromJSON(body)
	if err != nil {
		return nil, nil, err
	}
	if genesis.InitialHeight != 1 || len(genesis.Validators) != 4 && len(genesis.Validators) != 7 {
		return nil, nil, errors.New("unsupported orderer height or validator count")
	}
	allowed := genesis.ConsensusParams.Validator.PubKeyTypes
	if len(allowed) != 1 || allowed[0] != mldsa65.KeyType {
		return nil, nil, errors.New("orderer key type is not pinned to ML-DSA-65")
	}
	validators := make([]*types.Validator, 0, len(genesis.Validators))
	seen := make(map[string]bool, len(genesis.Validators))
	for _, validator := range genesis.Validators {
		if validator.PubKey == nil || validator.PubKey.Type() != mldsa65.KeyType || validator.Power != 1 {
			return nil, nil, errors.New("expected equal-weight ML-DSA-65 genesis validators")
		}
		address := string(validator.PubKey.Address())
		if seen[address] || !bytes.Equal(validator.Address, validator.PubKey.Address()) {
			return nil, nil, errors.New("duplicate or mismatched orderer validator")
		}
		seen[address] = true
		validators = append(validators, types.NewValidator(validator.PubKey, validator.Power))
	}
	return genesis, types.NewValidatorSet(validators), nil
}

func verifyProof(genesisPath, pin, proofPath string) (*receipt, error) {
	genesis, validators, err := loadGenesis(genesisPath, pin)
	if err != nil {
		return nil, err
	}
	body, err := readBounded(proofPath, proofLimit)
	if err != nil {
		return nil, err
	}
	decoder := json.NewDecoder(bytes.NewReader(body))
	decoder.DisallowUnknownFields()
	var evidence proof
	if err := decoder.Decode(&evidence); err != nil {
		return nil, err
	}
	if err := decoder.Decode(new(any)); err != io.EOF {
		return nil, errors.New("unexpected trailing proof data")
	}
	var block rpctypes.ResultBlock
	if err := cmtjson.Unmarshal(evidence.Block, &block); err != nil {
		return nil, fmt.Errorf("invalid orderer block: %w", err)
	}
	if err := block.Block.ValidateBasic(); err != nil {
		return nil, err
	}
	var signed rpctypes.ResultCommit
	if err := cmtjson.Unmarshal(evidence.Commit, &signed); err != nil {
		return nil, fmt.Errorf("invalid orderer commit: %w", err)
	}
	if err := signed.SignedHeader.ValidateBasic(genesis.ChainID); err != nil {
		return nil, err
	}

	header := block.Block.Header
	validatorHash := validators.Hash()
	if header.ChainID != genesis.ChainID || header.Height != signed.Height ||
		!bytes.Equal(header.Hash(), signed.Hash()) ||
		!bytes.Equal(header.ValidatorsHash, validatorHash) ||
		!bytes.Equal(header.NextValidatorsHash, validatorHash) {
		return nil, errors.New("orderer header, signed commitment, or static validators do not match")
	}
	if header.Height == genesis.InitialHeight && !header.LastBlockID.IsZero() ||
		header.Height > genesis.InitialHeight && !header.LastBlockID.IsComplete() {
		return nil, errors.New("invalid orderer parent")
	}
	if _, proposer := validators.GetByAddress(header.ProposerAddress); proposer == nil {
		return nil, errors.New("orderer proposer is outside the pinned validator set")
	}

	parts, err := block.Block.MakePartSet(types.BlockPartSizeBytes)
	if err != nil {
		return nil, err
	}
	id := types.BlockID{Hash: header.Hash(), PartSetHeader: parts.Header()}
	if !block.BlockID.Equals(id) || !signed.Commit.BlockID.Equals(id) {
		return nil, errors.New("orderer evidence block does not match the complete signed block ID")
	}
	if err := validators.VerifyCommit(genesis.ChainID, id, header.Height, signed.Commit); err != nil {
		return nil, fmt.Errorf("orderer native finality verification failed: %w", err)
	}
	report := &receipt{
		Height: header.Height, Hash: fmt.Sprintf("%X", []byte(id.Hash)),
		Parent: fmt.Sprintf("%X", []byte(header.LastBlockID.Hash)), Proposer: fmt.Sprintf("%X", []byte(header.ProposerAddress)),
		ChainID: genesis.ChainID, KeyType: mldsa65.KeyType, SignatureBytes: mldsa65.SignatureSize,
		Transactions: make([][]byte, 0, len(block.Block.Data.Txs)),
	}
	for _, signature := range signed.Commit.Signatures {
		if signature.BlockIDFlag == types.BlockIDFlagCommit {
			if len(signature.Signature) != mldsa65.SignatureSize {
				return nil, errors.New("unexpected ML-DSA-65 finality signature size")
			}
			report.Votes++
		}
	}
	for _, transaction := range block.Block.Data.Txs {
		report.Transactions = append(report.Transactions, transaction)
	}
	return report, nil
}

func run(args []string) error {
	if len(args) != 4 {
		return errors.New("usage: bridge-helper init <directory> <rpc-ports> <p2p-ports> | bridge-helper verify <genesis> <genesis-sha256> <proof>")
	}
	switch args[0] {
	case "init":
		return initNetwork(args[1], args[2], args[3])
	case "verify":
		report, err := verifyProof(args[1], args[2], args[3])
		if err != nil {
			return err
		}
		return json.NewEncoder(os.Stdout).Encode(report)
	default:
		return errors.New("unrecognized helper command")
	}
}

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
