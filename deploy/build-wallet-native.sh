#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    printf '%s\n' 'Usage: build-wallet-native.sh TARGET VERIFIED_INPUTS BUILD_DIRECTORY' >&2
    exit 2
fi
target=$1
archive=$(cd "$2" && pwd)
mkdir -p "$3"
build=$(cd "$3" && pwd)
case "$target:$(uname -sm)" in
    'linux-amd64:Linux x86_64') openssl_target=linux-x86_64; extension=so ;;
    'macos-arm64:Darwin arm64') openssl_target=darwin64-arm64-cc; extension=dylib ;;
    'macos-x64:Darwin x86_64') openssl_target=darwin64-x86_64-cc; extension=dylib ;;
    *) printf '%s\n' 'Build on the native target architecture' >&2; exit 2 ;;
esac

mkdir "$build/openssl" "$build/sodium" "$build/lib"
tar -xzf "$archive/openssl" -C "$build/openssl" --strip-components=1
tar -xzf "$archive/sodium" -C "$build/sodium" --strip-components=1
if [ "$extension" = dylib ]; then
    export MACOSX_DEPLOYMENT_TARGET=14.0
fi
export LC_ALL=C

(
    cd "$build/openssl"
    perl Configure "$openssl_target" shared no-tests no-docs no-apps no-legacy no-engine --prefix=/opt/sovereign-wallet
    make -j4 build_libs
)
(
    cd "$build/sodium"
    ./configure --enable-shared --disable-static --disable-dependency-tracking
    make -j4
    cp -L "src/libsodium/.libs/libsodium.$extension" "$build/lib/"
)
if [ "$extension" = dylib ]; then
    cp "$build/openssl/libcrypto.3.dylib" "$build/lib/"
    /usr/bin/install_name_tool -id @rpath/libcrypto.3.dylib "$build/lib/libcrypto.3.dylib"
    /usr/bin/install_name_tool -id @rpath/libsodium.dylib "$build/lib/libsodium.dylib"
else
    cp "$build/openssl/libcrypto.so.3" "$build/lib/"
fi
