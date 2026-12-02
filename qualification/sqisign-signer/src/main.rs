//! Run the v3 Rust signer on one disposable fixture per process.
use rand_core::OsRng;
use sqisign_rs::{generate, Level1, PublicKey, Signature, SigningKey};
use std::fs::{File, OpenOptions};
use std::io::{self, Read, Write};
use std::os::unix::fs::OpenOptionsExt;
use zeroize::Zeroizing;

const PUBLIC_KEY_BYTES: usize = 83;
const SECRET_KEY_BYTES: usize = 270;
const SIGNATURE_BYTES: usize = 200;
const MAX_MESSAGE_BYTES: usize = 1024 * 1024;

fn read(path: &str, minimum: usize, maximum: usize) -> io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    File::open(path)?
        .take((maximum + 1) as u64)
        .read_to_end(&mut bytes)?;
    if !(minimum..=maximum).contains(&bytes.len()) {
        return Err(io::ErrorKind::InvalidData.into());
    }
    Ok(bytes)
}

fn write_new(path: &str, bytes: &[u8]) -> io::Result<()> {
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?
        .write_all(bytes)
}

fn parse_error(_: sqisign_rs::Error) -> io::Error {
    io::ErrorKind::InvalidData.into()
}

fn run(verb: &str) -> io::Result<()> {
    match verb {
        "sizes" => println!("{PUBLIC_KEY_BYTES} {SECRET_KEY_BYTES} {SIGNATURE_BYTES}"),
        "architecture" => println!("{}", std::env::consts::ARCH),
        "keygen" => {
            let (public, secret) = generate::<Level1>(&mut OsRng);
            write_new("key.pub", &public.to_bytes())?;
            write_new("key.sec", &secret.to_bytes())?;
        }
        "sign" => {
            let encoded = Zeroizing::new(read("key.sec", SECRET_KEY_BYTES, SECRET_KEY_BYTES)?);
            let secret = SigningKey::<Level1>::from_bytes(&encoded).map_err(parse_error)?;
            let message = read("message.bin", 1, MAX_MESSAGE_BYTES)?;
            let signature = secret.sign(&message, &mut OsRng).map_err(parse_error)?;
            write_new("signature.bin", &signature.to_bytes())?;
        }
        "verify" => {
            let public = read("key.pub", PUBLIC_KEY_BYTES, PUBLIC_KEY_BYTES)?;
            let signature = read("signature.bin", SIGNATURE_BYTES, SIGNATURE_BYTES)?;
            let message = read("message.bin", 1, MAX_MESSAGE_BYTES)?;
            let valid = PublicKey::<Level1>::from_bytes(&public)
                .and_then(|key| {
                    let signature = Signature::<Level1>::from_bytes(&signature)?;
                    key.verify(&message, &signature)
                })
                .is_ok();
            println!("{}", if valid { "valid" } else { "invalid" });
        }
        _ => return Err(io::ErrorKind::InvalidInput.into()),
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let mut args = std::env::args().skip(1);
    let verb = args.next().ok_or(io::ErrorKind::InvalidInput)?;
    if args.next().is_some() {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    run(&verb)
}
