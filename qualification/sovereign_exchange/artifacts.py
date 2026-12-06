"""Read pinned upstream artifacts and compile the two isolated fixture contracts."""

from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import subprocess
from tarfile import open as open_tar

from ethereum.crypto.hash import keccak256


DIRECTORY = Path(__file__).resolve().parent
FIXTURE = 'ExchangeFixture.sol'
OZ_SOURCES = (
    'token/ERC20/ERC20.sol', 'token/ERC20/IERC20.sol', 'token/ERC20/extensions/IERC20Metadata.sol',
    'utils/Context.sol', 'interfaces/draft-IERC6093.sol',
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest_file(path):
    with path.open('rb') as source:
        return file_digest(source, 'sha256').hexdigest()


def _member(package, name):
    member = package.getmember('package/' + name)
    require(member.isfile() and 0 < member.size <= 4 * 1024 * 1024, f'Unexpected package member {name}')
    with package.extractfile(member) as source:
        return source.read()


def _artifact(package, name):
    value = json.loads(_member(package, f'build/{name}.json'))
    code = value['evm']
    creation, runtime = code['bytecode']['object'], code['deployedBytecode']['object']
    require(all(re.fullmatch(r'(?:[0-9a-f]{2})+', item) for item in (creation, runtime)), f'Invalid bytecode for {name}')
    return {'creation': creation, 'runtime': runtime}


def _fixtures(compiler, profile, imports, *, fixture=FIXTURE, names=('PoolCreation', 'TestAsset')):
    compiler = compiler.resolve(strict=True)
    require(digest_file(compiler) == profile['linux_x86_64_sha256'], 'Compiler differs from the selected Linux binary')
    version = subprocess.check_output([str(compiler), '--version'], text=True, timeout=10)
    require(profile['version'] in version, 'Compiler version differs from qualification pin')
    inputs = {fixture: (DIRECTORY / fixture).read_text(encoding='utf-8'), **imports}
    request = {'language': 'Solidity', 'sources': {name: {'content': src} for name, src in inputs.items()},
               'settings': {'optimizer': {'enabled': True, 'runs': 200}, 'evmVersion': profile['evm_version'],
                            'outputSelection': {fixture: {'*': ['evm.bytecode.object', 'evm.deployedBytecode.object']}}}}
    raw = json.dumps(request, sort_keys=True, separators=(',', ':')).encode()
    run = subprocess.run([str(compiler), '--standard-json'], input=raw, capture_output=True, check=True, timeout=60)
    result = json.loads(run.stdout)
    messages = [item['formattedMessage'] for item in result.get('errors', []) if item['severity'] == 'error']
    require(not messages, '\n'.join(messages))
    contracts = result['contracts'][fixture]
    bundled = {name: {'creation': contracts[name]['evm']['bytecode']['object'],
                      'runtime': contracts[name]['evm']['deployedBytecode']['object']}
               for name in names}
    record = {'input_sha256': sha256(raw).hexdigest(), 'output_sha256': sha256(run.stdout).hexdigest(),
              'sources': {name: sha256(src.encode()).hexdigest() for name, src in inputs.items()}}
    return bundled, record


def load_artifacts(directory, compiler):
    pins = json.loads((DIRECTORY / 'inputs.json').read_bytes())
    archives = {}
    for label, pin in pins['packages'].items():
        path = directory / pin['file']
        require(digest_file(path) == pin['sha256'], f'Upstream archive differs from the {label} pin')
        archives[label] = path
    with open_tar(archives['core'], 'r:gz') as package:
        artifacts = {name: _artifact(package, name) for name in ('UniswapV2Factory', 'UniswapV2Pair')}
    with open_tar(archives['periphery'], 'r:gz') as package:
        artifacts['UniswapV2Router02'] = _artifact(package, 'UniswapV2Router02')
        router_library = _member(package, 'contracts/libraries/UniswapV2Library.sol').decode('utf-8')
    pair_init_hash = keccak256(bytes.fromhex(artifacts['UniswapV2Pair']['creation'])).hex()
    require(pair_init_hash in router_library, 'Router and factory use different CREATE2 pair identities')
    with open_tar(archives['openzeppelin'], 'r:gz') as package:
        imports = {'@openzeppelin/contracts/' + name: _member(package, name).decode('utf-8') for name in OZ_SOURCES}
    compiled, record = _fixtures(compiler, pins['compiler'], imports)
    artifacts.update(compiled)
    receipt = {**pins, 'fixture_compilation': record, 'pair_init_keccak256': pair_init_hash,
               'artifact_sha256': {name: {part: sha256(bytes.fromhex(value)).hexdigest() for part, value in parts.items()}
                                   for name, parts in artifacts.items()}}
    return artifacts, receipt
