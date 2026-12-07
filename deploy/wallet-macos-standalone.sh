#!/bin/sh
set -eu
umask 077

resources="$(CDPATH= cd -- "$(/usr/bin/dirname -- "$0")/../Resources" && pwd -P)"
native="$resources/native"
python="$resources/python/bin/python3.14"

if [ ! -x "$python" ] || [ ! -x "$native/bin/openssl" ] ||
   [ ! -r "$native/lib/libcrypto.3.dylib" ] || [ ! -r "$native/lib/libsodium.dylib" ]; then
  message='The wallet installation is incomplete. Download a fresh copy. / L’installation du portefeuille est incomplète. Téléchargez une nouvelle copie.'
  printf '%s\n' "$message" >&2
  if [ "$#" -eq 0 ]; then
    /usr/bin/osascript -e 'on run argv' -e 'display alert "SOVEREIGN Wallet" message (item 1 of argv)' -e 'end run' "$message" || :
  fi
  exit 2
fi

unset DYLD_LIBRARY_PATH DYLD_FALLBACK_LIBRARY_PATH DYLD_FRAMEWORK_PATH DYLD_FALLBACK_FRAMEWORK_PATH
unset DYLD_INSERT_LIBRARIES DYLD_ROOT_PATH DYLD_VERSIONED_LIBRARY_PATH DYLD_VERSIONED_FRAMEWORK_PATH
unset SSL_CERT_DIR OPENSSL_CONF_INCLUDE OPENSSL_ENGINES OPENSSL_MODULES
export PATH="$native/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export CRYPTOGENESIS_LIBSODIUM="$native/lib/libsodium.dylib"
export CRYPTOGENESIS_LIBCRYPTO="$native/lib/libcrypto.3.dylib"
export OPENSSL_CONF=/dev/null
export SSL_CERT_FILE=/etc/ssl/cert.pem

if [ "$#" -eq 0 ]; then set -- --launch; fi
case "$1" in
  --verify-update) shift; exec "$python" -I -B "$resources/update.py" "$@" ;;
  *) exec "$python" -I -B "$resources/launch.py" "$@" ;;
esac
