#!/bin/sh
set -eu

if [ "$#" -ne 4 ]; then
    printf '%s\n' 'Usage: package-wallet-deb.sh STAGED_APP VERSION OUTPUT FILES_ROOT' >&2
    exit 2
fi
stage=$1
version=$2
output=$3
root=$4
script_dir=$(cd "$(dirname "$0")" && pwd)
mkdir "$root"
install -d "$root/DEBIAN" "$root/opt/sovereign-wallet" "$root/usr/bin" \
    "$root/usr/share/applications" "$root/usr/share/icons/hicolor/512x512/apps"
cp -a "$stage/." "$root/opt/sovereign-wallet/"
ln -s /opt/sovereign-wallet/sovereign-wallet "$root/usr/bin/sovereign-wallet-desktop"
install -m 0644 "$script_dir/wallet-desktop.png" "$root/usr/share/icons/hicolor/512x512/apps/sovereign-wallet.png"
cat > "$root/DEBIAN/control" <<CONTROL
Package: sovereign-wallet
Version: $version
Architecture: amd64
Maintainer: MONTREAL.AI
Section: utils
Priority: optional
Depends: libc6 (>= 2.35), xdg-utils
Description: SOVEREIGN Wallet for controlled TEST networks
 Local self-custody with a graphical wallet and encrypted backups.
CONTROL
cat > "$root/usr/share/applications/sovereign-wallet.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=SOVEREIGN Wallet
Comment=Open your local TEST wallet
Comment[fr]=Ouvrir votre portefeuille TEST local
Exec=/usr/bin/sovereign-wallet-desktop
Icon=sovereign-wallet
Terminal=false
Categories=Utility;
StartupNotify=false
DESKTOP
dpkg-deb --root-owner-group --build "$root" "$output"
