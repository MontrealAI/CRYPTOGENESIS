#!/bin/sh
# Engineering only. Run from the extracted macOS source directory.
set -eu
app='SOVEREIGN NODE TEST Reader.app'
mkdir "$app"
mkdir "$app/Contents" "$app/Contents/MacOS" "$app/Contents/Resources"
cp Info.plist "$app/Contents/"
cp index.html "$app/Contents/Resources/"
xcrun clang -arch arm64 -arch x86_64 -mmacosx-version-min=12.0 -fobjc-arc -framework AppKit main.m -o "$app/Contents/MacOS/Reader"
plutil -lint "$app/Contents/Info.plist"
lipo -verify_arch arm64 x86_64 "$app/Contents/MacOS/Reader"
