// The qualification probe consumes and emits only public material. Signing
// generates a fresh, disposable key in memory for each request.
package main

import (
	"bytes"
	"crypto/x509/pkix"
	"encoding/asn1"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"runtime/debug"

	"github.com/cloudflare/circl/sign"
	"github.com/cloudflare/circl/sign/mldsa/mldsa65"
	"github.com/cloudflare/circl/sign/slhdsa"
)

const module = "github.com/cloudflare/circl"
const version = "v1.6.3"
const checksum = "h1:9GPOhQGF9MCYUeXyMYlqTR6a5gTrgR/fBLXvUgtVcg8="
const maxRequest = 6 << 20

type request struct {
	Operation string `json:"operation"`
	Algorithm string `json:"algorithm"`
	Context   string `json:"context"`
	Message   []byte `json:"message"`
	PublicKey []byte `json:"public_key"`
	Signature []byte `json:"signature"`
}

type response struct {
	Verified      bool   `json:"verified"`
	PublicKey     []byte `json:"public_key,omitempty"`
	Signature     []byte `json:"signature,omitempty"`
	OtherContext  []byte `json:"other_context_signature,omitempty"`
	GoVersion     string `json:"go_version"`
	CIRCLVersion  string `json:"circl_version"`
	CIRCLChecksum string `json:"circl_checksum"`
}

type subjectPublicKeyInfo struct {
	Algorithm pkix.AlgorithmIdentifier
	PublicKey asn1.BitString
}

func selectScheme(name string) (sign.Scheme, asn1.ObjectIdentifier, error) {
	switch name {
	case "ml-dsa-65":
		return mldsa65.Scheme(), asn1.ObjectIdentifier{2, 16, 840, 1, 101, 3, 4, 3, 18}, nil
	case "slh-dsa-sha2-128f":
		return slhdsa.SHA2_128f.Scheme(), asn1.ObjectIdentifier{2, 16, 840, 1, 101, 3, 4, 3, 21}, nil
	default:
		return nil, nil, errors.New("unsupported probe algorithm")
	}
}

func verify(req request, scheme sign.Scheme, oid asn1.ObjectIdentifier, opts *sign.SignatureOpts) bool {
	var info subjectPublicKeyInfo
	rest, err := asn1.Unmarshal(req.PublicKey, &info)
	if err != nil || len(rest) != 0 || !info.Algorithm.Algorithm.Equal(oid) ||
		len(info.Algorithm.Parameters.FullBytes) != 0 ||
		info.PublicKey.BitLength != scheme.PublicKeySize()*8 ||
		len(req.Signature) != scheme.SignatureSize() {
		return false
	}
	canonical, err := asn1.Marshal(info)
	if err != nil || !bytes.Equal(canonical, req.PublicKey) {
		return false
	}
	key, err := scheme.UnmarshalBinaryPublicKey(info.PublicKey.Bytes)
	return err == nil && scheme.Verify(key, req.Message, req.Signature, opts)
}

func signFresh(req request, result *response, scheme sign.Scheme, oid asn1.ObjectIdentifier, opts *sign.SignatureOpts) error {
	if len(req.Context) == 255 || len(req.PublicKey) != 0 || len(req.Signature) != 0 {
		return errors.New("invalid disposable signing request")
	}
	public, private, err := scheme.GenerateKey()
	if err != nil {
		return err
	}
	raw, err := public.MarshalBinary()
	if err != nil {
		return err
	}
	result.PublicKey, err = asn1.Marshal(subjectPublicKeyInfo{
		Algorithm: pkix.AlgorithmIdentifier{Algorithm: oid},
		PublicKey: asn1.BitString{Bytes: raw, BitLength: len(raw) * 8},
	})
	if err != nil {
		return err
	}
	result.Signature = scheme.Sign(private, req.Message, opts)
	other := &sign.SignatureOpts{Context: req.Context + "!"}
	result.OtherContext = scheme.Sign(private, req.Message, other)
	if !scheme.Verify(public, req.Message, result.Signature, opts) ||
		!scheme.Verify(public, req.Message, result.OtherContext, other) {
		return errors.New("disposable CIRCL signature did not verify")
	}
	return nil
}

func run() error {
	build, ok := debug.ReadBuildInfo()
	if !ok || build.GoVersion != "go1.26.5" {
		return errors.New("probe requires the pinned Go 1.26.5 toolchain")
	}
	result := response{GoVersion: build.GoVersion}
	for _, dep := range build.Deps {
		if dep.Path == module && dep.Version == version && dep.Sum == checksum && dep.Replace == nil {
			result.CIRCLVersion, result.CIRCLChecksum = dep.Version, dep.Sum
		}
	}
	if result.CIRCLVersion == "" {
		return errors.New("probe requires the pinned, unreplaced CIRCL module")
	}

	limited := &io.LimitedReader{R: os.Stdin, N: maxRequest}
	decoder := json.NewDecoder(limited)
	decoder.DisallowUnknownFields()
	var req request
	if err := decoder.Decode(&req); err != nil {
		return errors.New("invalid request encoding")
	}
	if decoder.Decode(new(any)) != io.EOF || limited.N == 0 ||
		len(req.Context) > 255 || len(req.Message) > 4<<20 {
		return errors.New("unexpected trailing or oversized probe input")
	}
	scheme, oid, err := selectScheme(req.Algorithm)
	if err != nil {
		return err
	}
	opts := &sign.SignatureOpts{Context: req.Context}
	switch req.Operation {
	case "verify":
		result.Verified = verify(req, scheme, oid, opts)
	case "sign":
		if err := signFresh(req, &result, scheme, oid, opts); err != nil {
			return err
		}
	default:
		return errors.New("unknown probe operation")
	}
	return json.NewEncoder(os.Stdout).Encode(result)
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
