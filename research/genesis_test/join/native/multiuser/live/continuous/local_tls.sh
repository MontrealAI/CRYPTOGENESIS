#!/bin/sh
# Set up a disposable browser home for a loopback TEST run only.
set -eu
umask 077
home=$1
mkdir "$home"
mkdir -p "$home/.pki/nssdb"
certutil -N -d "sql:$home/.pki/nssdb" --empty-password
openssl req -x509 -newkey rsa:2048 -nodes -subj /CN=localhost \
    -addext subjectAltName=DNS:localhost -days 1 \
    -keyout "$home/test.key" -out "$home/test.pem" 2>/dev/null
certutil -A -d "sql:$home/.pki/nssdb" -n loopback -t 'C,,' -i "$home/test.pem"
