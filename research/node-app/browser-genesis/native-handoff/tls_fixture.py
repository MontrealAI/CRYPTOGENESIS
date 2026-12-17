"""Generate two disposable loopback TLS origins and specific Chromium SPKI pins."""
import base64
import hashlib
import ssl
import subprocess

def tls_fixture(directory, index):
    directory.mkdir(mode=0o700)
    pem, key = directory / "loopback.pem", directory / "loopback.key"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "ec",
        "-pkeyopt", "ec_paramgen_curve:P-256", "-sha256", "-nodes", "-days", "1",
        "-subj", f"/CN=disposable-loopback-{index}", "-addext", "subjectAltName=IP:127.0.0.1",
        "-out", pem, "-keyout", key], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    public = subprocess.check_output(["openssl", "x509", "-in", pem, "-pubkey", "-noout"])
    spki = subprocess.run(["openssl", "pkey", "-pubin", "-outform", "DER"], input=public,
        check=True, capture_output=True).stdout
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(pem, key)
    return context, base64.b64encode(hashlib.sha256(spki).digest()).decode("ascii")
