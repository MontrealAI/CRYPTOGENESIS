//! Isolated Prague comparison for static calls and existing contract storage.

use std::collections::HashMap;
use std::io::{self, BufRead, Read, Write};

use revm::context::TxEnv;
use revm::context_interface::{result::EVMError, JournalTr};
use revm::database_interface::DBErrorMarker;
use revm::handler::{pre_execution, Handler, MainnetHandler};
use revm::interpreter::interpreter_action::{CallInput, CallInputs, CallScheme, CallValue, FrameInit, FrameInput};
use revm::interpreter::SharedMemory;
use revm::primitives::{hardfork::SpecId, hex, Address, Bytes, Log, B256, U256};
use revm::state::{AccountInfo, Bytecode, EvmState};
use revm::{Context, Database, MainBuilder, MainContext};
use serde::{de::DeserializeOwned, Deserialize};
use serde_json::{json, Map, Value};

const MAX_FRAME: u64 = 2 * 1024 * 1024;
const MAX_MESSAGE_GAS: u64 = 2_000_000;
const BLOCK_GAS_LIMIT: u64 = 8_000_000;
const MAX_DATA_CHARS: usize = 2 * 49_152;
const MAX_SLOT_WRITES: usize = 256;
const MAX_RECORDS: usize = 24;
const MAX_LOG_BYTES: usize = 8_192;
const NATIVE_PREFIX: [u8; 12] = [255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 1];

fn fault(message: impl std::fmt::Display) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message.to_string())
}

#[derive(Debug)]
struct BrokerError(io::Error);

impl std::fmt::Display for BrokerError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { self.0.fmt(f) }
}

impl std::error::Error for BrokerError {}
impl DBErrorMarker for BrokerError {}
impl From<io::Error> for BrokerError {
    fn from(error: io::Error) -> Self { Self(error) }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    actor: u64,
    chain: String,
    tip: Option<String>,
    height: u64,
    timestamp: u64,
    #[serde(rename = "static")]
    static_call: bool,
    message: Message,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Message {
    to: String,
    code: String,
    gas: u64,
    data: String,
    value: u64,
}

#[derive(Deserialize)]
struct AccountRow {
    nonce: u64,
    balance: u64,
    #[serde(default)]
    code: String,
}

#[derive(Deserialize)]
struct RowReply { row: Option<AccountRow> }

#[derive(Deserialize)]
struct SlotReply { word: Option<String> }

fn read_frame<T: DeserializeOwned>(input: &mut impl BufRead) -> io::Result<T> {
    let mut frame = Vec::new();
    input.take(MAX_FRAME + 2).read_until(b'\n', &mut frame)?;
    if frame.last() != Some(&b'\n') || frame.len() as u64 > MAX_FRAME + 1 {
        return Err(fault("invalid authenticated broker frame"));
    }
    serde_json::from_slice(&frame).map_err(fault)
}

fn write_frame(output: &mut impl Write, frame: Value) -> io::Result<()> {
    serde_json::to_writer(&mut *output, &frame).map_err(fault)?;
    output.write_all(b"\n")?;
    output.flush()
}

struct Broker<R, W> {
    input: R,
    output: W,
    code: HashMap<B256, Bytecode>,
    original_accounts: HashMap<Address, Option<AccountInfo>>,
    height: u64,
    parent: B256,
}

impl<R: BufRead, W: Write> Database for Broker<R, W> {
    type Error = BrokerError;

    fn basic(&mut self, address: Address) -> Result<Option<AccountInfo>, Self::Error> {
        write_frame(&mut self.output, json!({"read": hex::encode(address)}))?;
        let reply: RowReply = read_frame(&mut self.input)?;
        let account = reply.row.map(|row| -> io::Result<AccountInfo> {
            let bytes = hex::decode(row.code).map_err(fault)?;
            let code = Bytecode::new_raw_checked(Bytes::from(bytes)).map_err(fault)?;
            let hash = code.hash_slow();
            self.code.insert(hash, code.clone());
            Ok(AccountInfo { balance: U256::from(row.balance), nonce: row.nonce,
                             code_hash: hash, code: Some(code), ..Default::default() })
        }).transpose()?;
        self.original_accounts.insert(address, account.clone());
        Ok(account)
    }

    fn code_by_hash(&mut self, hash: B256) -> Result<Bytecode, Self::Error> {
        self.code.get(&hash).cloned().ok_or_else(|| fault("code has no authenticated account read").into())
    }

    fn storage(&mut self, address: Address, index: U256) -> Result<U256, Self::Error> {
        write_frame(&mut self.output, json!({"slot": [hex::encode(address), format!("{index:064x}")]}))?;
        let reply: SlotReply = read_frame(&mut self.input)?;
        reply.word.map_or(Ok(U256::ZERO), |value| U256::from_str_radix(&value, 16).map_err(|e| fault(e).into()))
    }

    fn block_hash(&mut self, number: u64) -> Result<B256, Self::Error> {
        Ok(if number == self.height - 1 { self.parent } else { B256::ZERO })
    }
}

fn shadow_records(state: &EvmState, originals: &HashMap<Address, Option<AccountInfo>>) -> io::Result<Option<Value>> {
    let mut records = Map::new();
    let mut written = 0;
    for (address, account) in state {
        let original = originals.get(address).ok_or_else(|| fault("unread account in shadow state"))?;
        let original = match original {
            Some(info) => info,
            None if account.is_empty() && account.changed_storage_slots().next().is_none() => continue,
            None => return Err(fault("account creation is outside the storage shadow")),
        };
        if account.is_created() || account.is_selfdestructed()
            || account.info.nonce != original.nonce || account.info.balance != original.balance
            || account.info.code_hash != original.code_hash
        {
            return Err(fault("account lifecycle changes are outside the storage shadow"));
        }
        let mut slots = Map::new();
        for (key, slot) in account.changed_storage_slots() {
            if address.as_slice().starts_with(&NATIVE_PREFIX) {
                return Err(fault("native account storage is outside the storage shadow"));
            }
            written += 1;
            let value = slot.present_value();
            slots.insert(format!("{key:064x}"), if value.is_zero() { Value::Null } else { json!(format!("{value:064x}")) });
        }
        if slots.is_empty() {
            continue;
        }
        if written > MAX_SLOT_WRITES || records.len() == MAX_RECORDS {
            return Ok(None);
        }
        let code = original.code.as_ref().ok_or_else(|| fault("storage write has no predecessor code"))?;
        let balance = u64::try_from(original.balance).map_err(fault)?;
        records.insert(hex::encode(address), json!({"balance": balance, "nonce": original.nonce,
            "code": hex::encode(code.original_bytes()), "slots": slots}));
    }
    Ok(Some(Value::Object(records)))
}

fn receipt_logs(logs: &[Log]) -> io::Result<Option<Value>> {
    if logs.len() > 64 {
        return Ok(None);
    }
    let result = json!(logs.iter().map(|entry| json!({"address": hex::encode(entry.address),
        "topics": entry.data.topics().iter().map(hex::encode).collect::<Vec<_>>(),
        "data": hex::encode(&entry.data.data)})).collect::<Vec<_>>());
    Ok((serde_json::to_vec(&result).map_err(fault)?.len() <= MAX_LOG_BYTES).then_some(result))
}

fn execute<R: BufRead, W: Write>(request: Request, db: &mut Broker<R, W>, shadow: bool) -> io::Result<Value> {
    if (!request.static_call && !shadow) || request.message.value != 0 || request.actor == 0 || request.height == 0
        || request.message.gas == 0 || request.message.gas > MAX_MESSAGE_GAS || request.timestamp == 0
        || request.message.data.len() > MAX_DATA_CHARS
    {
        return Err(fault("the prototype requires a bounded zero-value Prague call"));
    }
    // The issued broker has already matched this commitment to the target
    // runtime in the certified state before launching the candidate.
    let valid_digest = |part: &str| {
        part.len() == 96 && part.bytes().all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
    };
    if !request.message.code.split_once(':').is_some_and(|(first, second)| {
        valid_digest(first) && valid_digest(second)
    }) {
        return Err(fault("invalid authenticated runtime commitment"));
    }
    let chain = request.chain.get(..16).ok_or_else(|| fault("invalid chain commitment"))?;
    let chain_id = u64::from_str_radix(chain, 16).map_err(fault)?;
    let target: Address = request.message.to.parse().map_err(fault)?;
    let mut actor = [255; 20];
    actor[11] = 1;
    actor[12..].copy_from_slice(&request.actor.to_be_bytes());
    let caller = Address::from(actor);
    db.height = request.height;
    db.parent = request.tip.map_or(Ok(B256::ZERO), |tip| {
        tip.get(..64).ok_or_else(|| fault("invalid parent commitment"))?.parse().map_err(fault)
    })?;

    let mut context = Context::mainnet().with_db(db).modify_cfg_chained(|cfg| {
        cfg.chain_id = chain_id;
        cfg.set_spec_and_mainnet_gas_params(SpecId::PRAGUE);
    });
    context.block.number = U256::from(request.height);
    context.block.timestamp = U256::from(request.timestamp);
    context.block.gas_limit = BLOCK_GAS_LIMIT;
    context.block.prevrandao = Some(B256::ZERO);
    context.tx = TxEnv { caller, gas_limit: request.message.gas, ..Default::default() };
    let mut engine = context.build_mainnet();
    pre_execution::load_accounts::<_, BrokerError>(&mut engine).map_err(fault)?;
    let mut warm = revm::primitives::AddressMap::default();
    warm.insert(caller, Default::default());
    warm.insert(target, Default::default());
    engine.ctx.journaled_state.warm_access_list(warm);
    engine.ctx.journaled_state.load_account(caller).map_err(fault)?;
    let account = engine.ctx.journaled_state.load_account_with_code(target).map_err(fault)?;
    let code = account.data.info.code.clone().unwrap_or_default();
    if code.is_eip7702() {
        return Err(fault("delegated bytecode has not been qualified in the static adapter"));
    }
    let code_hash = account.data.info.code_hash;
    let input = FrameInit {
        depth: 0,
        memory: SharedMemory::new(),
        frame_input: FrameInput::Call(Box::new(CallInputs {
            input: CallInput::Bytes(Bytes::from(hex::decode(request.message.data).map_err(fault)?)),
            return_memory_offset: 0..0,
            gas_limit: request.message.gas,
            reservoir: 0,
            bytecode_address: target,
            known_bytecode: (code_hash, code),
            target_address: target,
            caller,
            value: CallValue::Apparent(U256::ZERO),
            scheme: CallScheme::Call,
            is_static: request.static_call,
            charged_new_account_state_gas: false,
        })),
    };
    let mut handler = MainnetHandler::<_, EVMError<BrokerError>, _>::default();
    let result = handler.run_exec_loop(&mut engine, input).map_err(fault)?.into_interpreter_result();
    let journal = &engine.ctx.journaled_state;
    let ok = result.result.is_ok();
    if (request.static_call || !ok) && !journal.logs().is_empty() {
        return Err(fault("a static or reverted call produced retained logs"));
    }
    let remaining = if ok || result.result.is_revert() { result.gas.remaining() } else { 0 };
    if result.output.len() > 16_384 {
        return Ok(json!({"limit": true}));
    }
    let Some(logs) = receipt_logs(journal.logs())? else {
        return Ok(json!({"limit": true}));
    };
    let records = if !request.static_call && ok {
        let Some(records) = shadow_records(&journal.state, &journal.database.original_accounts)? else {
            return Ok(json!({"limit": true}));
        };
        records
    } else {
        json!({})
    };
    Ok(json!({"records": records, "balances": {}, "receipt": {
        "address": hex::encode(target), "outcome": if ok { "success" } else { "reverted" },
        "logs": logs, "gas_used": request.message.gas - remaining, "output": hex::encode(result.output)
    }}))
}

fn main() -> io::Result<()> {
    let mut args = std::env::args_os().skip(1);
    let shadow = match args.next().as_deref() {
        None => false,
        Some(flag) if flag == "--shadow-existing-storage" && args.next().is_none() => true,
        _ => return Err(fault("unsupported shadow invocation")),
    };
    let mut broker = Broker { input: io::stdin().lock(), output: io::stdout().lock(),
                              code: HashMap::new(), original_accounts: HashMap::new(), height: 1, parent: B256::ZERO };
    let request = read_frame(&mut broker.input)?;
    let result = execute(request, &mut broker, shadow)?;
    write_frame(&mut broker.output, json!({"result": result}))
}
