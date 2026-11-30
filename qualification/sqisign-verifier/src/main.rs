use sqisign_verify::{Level1, PublicKey, Signature, Verifier};
use std::{env, fs, path::Path};

const PUBLIC_KEY_BYTES: usize = 83;
const SIGNATURE_BYTES: usize = 200;
const MAX_RECORDS: usize = 100;
const MAX_MESSAGE_BYTES: usize = 3_300;
const MAX_INPUT_BYTES: usize =
    MAX_RECORDS * (4 + PUBLIC_KEY_BYTES + SIGNATURE_BYTES + MAX_MESSAGE_BYTES);

struct Record<'a> {
    public_key: &'a [u8],
    signature: &'a [u8],
    message: &'a [u8],
}

fn take<'a>(input: &mut &'a [u8], length: usize) -> Result<&'a [u8], &'static str> {
    let (head, tail) = input.split_at_checked(length).ok_or("truncated fixture")?;
    *input = tail;
    Ok(head)
}

fn records(mut input: &[u8]) -> Result<Vec<Record<'_>>, &'static str> {
    let mut records = Vec::new();
    while !input.is_empty() {
        let length_bytes: [u8; 4] = take(&mut input, 4)?.try_into().unwrap();
        let length = u32::from_be_bytes(length_bytes) as usize;
        if !(1..=MAX_MESSAGE_BYTES).contains(&length) || records.len() == MAX_RECORDS {
            return Err("fixture exceeds the qualification bounds");
        }
        records.push(Record {
            public_key: take(&mut input, PUBLIC_KEY_BYTES)?,
            signature: take(&mut input, SIGNATURE_BYTES)?,
            message: take(&mut input, length)?,
        });
    }
    if records.len() < 2 {
        return Err("a wrong-key control needs distinct public keys");
    }
    Ok(records)
}

fn check(path: &Path) -> Result<(), Box<dyn std::error::Error>> {
    if fs::metadata(path)?.len() > MAX_INPUT_BYTES as u64 {
        return Err("fixture exceeds the byte limit".into());
    }
    let input = fs::read(path)?;
    let records = records(&input)?;
    for (index, record) in records.iter().enumerate() {
        let key = PublicKey::<Level1>::from_bytes(record.public_key)
            .map_err(|_| "valid public key failed decoding")?;
        let signature = Signature::<Level1>::from_bytes(record.signature)
            .map_err(|_| "valid signature failed decoding")?;
        key.verify(record.message, &signature)
            .map_err(|_| format!("valid signature at record {index} failed verification"))?;

        let peer = &records[(index + 1) % records.len()];
        if peer.public_key == record.public_key {
            return Err("public keys matched in wrong-key control".into());
        }
        let wrong_key = PublicKey::<Level1>::from_bytes(peer.public_key)
            .map_err(|_| "wrong-key control failed key decoding")?;
        if wrong_key.verify(record.message, &signature).is_ok() {
            return Err(format!("wrong-key control at record {index} was accepted").into());
        }
        let mut changed = record.message.to_vec();
        changed[0] ^= 1;
        if key.verify(&changed, &signature).is_ok() {
            return Err(format!("changed message at record {index} was accepted").into());
        }
        if Signature::<Level1>::from_bytes(&record.signature[..SIGNATURE_BYTES - 1]).is_ok() {
            return Err("truncated signature was accepted".into());
        }
        if PublicKey::<Level1>::from_bytes(&record.public_key[..PUBLIC_KEY_BYTES - 1]).is_ok() {
            return Err("truncated public key was accepted".into());
        }
    }
    println!("{}", records.len());
    Ok(())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args_os().skip(1);
    let fixture = args.next().ok_or("expected one public fixture file")?;
    if args.next().is_some() {
        return Err("expected one public fixture file".into());
    }
    sqisign_verify::fp::force_portable_arithmetic();
    check(Path::new(&fixture))
}
