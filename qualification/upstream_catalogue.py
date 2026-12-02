"""Fixed public declaration scopes for reproducible, passive upstream observation."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class Scope:
    repository: str
    path: str
    pattern: str
    positive: str

    def names(self, body):
        return sorted(set(re.findall(self.pattern, body.decode('utf-8'), re.MULTILINE)))


PYTHON = r'^\s*(?:async\s+)?(?:class|def)\s+([A-Za-z_][A-Za-z0-9_]*)\b'
SCOPES = {
    'native-protocol': Scope('MontrealAI/CRYPTOGENESIS', 'cryptogenesis/ledger.py', PYTHON, 'def observation_control(): pass'),
    'economics': Scope('QuantEcon/QuantEcon.py', 'quantecon/_lss.py', PYTHON, 'class ObservationControl: pass'),
    'ai': Scope('onnx/onnx', 'onnx/onnx.proto3', r'^\s*(?:message|enum)\s+(\w+)', 'message ObservationControl {}'),
    'mathematics': Scope('leanprover-community/mathlib4', 'Mathlib/Algebra/Group/Defs.lean',
                         r'^\s*(?:protected\s+)?(?:class|lemma|theorem|def|abbrev|structure)\s+([\w.\x27]+)',
                         'theorem observationControl : True := trivial'),
    'cryptography': Scope('openssl/openssl', 'include/openssl/evp.h.in', r'\b(EVP_[A-Za-z0-9_]+)\s*\(', 'int EVP_observation_control(void);'),
    'distributed-systems': Scope('etcd-io/etcd', 'api/etcdserverpb/rpc.proto', r'^\s*rpc\s+(\w+)\s*\(', 'rpc ObservationControl(Request) returns (Reply);'),
    'languages': Scope('python/cpython', 'Grammar/python.gram', r'^([a-z_][a-z_0-9]*)(?:\[[^\]\n]*\])?(?:\([^\n)]*\))?:', 'observation_control: NAME'),
    'verification': Scope('Z3Prover/z3', 'src/api/z3_api.h', r'\b(Z3_[a-z][A-Za-z_0-9]+)\s*\(', 'void Z3_observation_control(void);'),
    'hardware': Scope('lowRISC/opentitan', 'hw/top_earlgrey/data/top_earlgrey.hjson',
                      r'\bname\s*:\s*"([A-Za-z_][A-Za-z0-9_]*)"', 'name: "ObservationControl"'),
    'networking': Scope('curl/curl', 'include/curl/curl.h', r'\b(CURLOPT_[A-Z_0-9]+)\b', 'CURLOPT_OBSERVATION_CONTROL'),
    'storage': Scope('meta/rocksdb', 'include/rocksdb/options.h',
                     r'^\s*(?:bool|size_t|uint64_t|int)\s+([a-z][a-z0-9_]*)\s*(?:[=;{])', 'bool observation_control = false;'),
    'computational-architectures': Scope('riscv/riscv-opcodes', 'extensions/rv_i',
                                        r'^([a-z][a-z0-9_.]+)\s+[^\n]+', 'observation.control rd rs1')
}
