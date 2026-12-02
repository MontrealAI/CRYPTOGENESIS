#!/bin/sh
set -eu
umask 077

case "$(/usr/bin/uname -sm)" in
  'Darwin arm64') prefix=/opt/homebrew ;;
  'Darwin x86_64') prefix=/usr/local ;;
  *) printf '%s\n' 'This wallet bundle requires macOS. / Ce portefeuille nécessite macOS.' >&2; exit 2 ;;
esac

resources=$(/usr/bin/dirname -- "$0")/../Resources
sodium="$prefix/opt/libsodium/lib/libsodium.dylib"
openssl="$prefix/opt/openssl@3/bin/openssl"
if [ ! -r "$sodium" ] || [ ! -x "$openssl" ]; then
  message='Install Homebrew OpenSSL 3 and libsodium before opening SOVEREIGN Wallet. / Installez OpenSSL 3 et libsodium avec Homebrew avant d’ouvrir le portefeuille SOVEREIGN.'
else
  for python in "$prefix/opt/python@3.13/bin/python3.13" "$prefix/bin/python3" \
      /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13; do
    if [ -x "$python" ] && "$python" -I -B -c 'import sys; assert sys.version_info >= (3, 12)' 2>/dev/null; then
      export PATH="$prefix/opt/openssl@3/bin:/usr/bin:/bin:/usr/sbin:/sbin"
      export CRYPTOGENESIS_LIBSODIUM="$sodium"
      if [ "$#" -eq 0 ]; then set -- --launch; fi
      case "$1" in
        --verify-update) shift; exec "$python" -I -B "$resources/update.py" "$@" ;;
        *) exec "$python" -I -B "$resources/launch.py" "$@" ;;
      esac
    fi
  done
  message='Install Python 3.13 before opening SOVEREIGN Wallet. / Installez Python 3.13 avant d’ouvrir le portefeuille SOVEREIGN.'
fi

printf '%s\n' "$message" >&2
if [ "$#" -eq 0 ]; then
  /usr/bin/osascript -e 'on run argv' -e 'display alert "SOVEREIGN Wallet" message (item 1 of argv)' -e 'end run' "$message" || :
fi
exit 2
