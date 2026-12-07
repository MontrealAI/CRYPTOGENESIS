#!/bin/sh
set -eu

if [ "$#" -ne 3 ]; then
    printf '%s\n' 'Usage: package-wallet-dmg.sh STAGED_APP OUTPUT --candidate|--release' >&2
    exit 2
fi
app=$1
image=$2
mode=$3
scripts=$(cd "$(dirname "$0")" && pwd)
test -d "$app"
test ! -e "$image"
case "$mode" in
    --candidate)
        identity=-
        timestamp=--timestamp=none
        ;;
    --release)
        identity=${SOVEREIGN_DEVELOPER_ID:?Select a Developer ID Application identity from the signing keychain}
        team=${SOVEREIGN_APPLE_TEAM_ID:?Set the independently confirmed Apple team identifier}
        profile=${SOVEREIGN_NOTARY_PROFILE:?Select an authorized notarytool keychain profile}
        case "$identity" in 'Developer ID Application: '*) ;; *) exit 2 ;; esac
        test -r "$app/Contents/Resources/update-policy.json"
        timestamp=--timestamp
        ;;
    *) exit 2 ;;
esac

# Sign the interpreter and its Mach-O libraries before sealing the outer app.
# Keep Hardened Runtime and library validation enabled.
find "$app/Contents/Frameworks" "$app/Contents/Resources/python" -type f -exec /bin/sh -eu -c '
    identity=$1
    timestamp=$2
    shift 2
    for binary do
        case "$(/usr/bin/file -b "$binary")" in
            *Mach-O*) /usr/bin/codesign --force --sign "$identity" --options runtime "$timestamp" "$binary" ;;
        esac
    done
' sign-runtime "$identity" "$timestamp" {} +
/usr/bin/codesign --force --sign "$identity" --options runtime "$timestamp" "$app"
/usr/bin/codesign --verify --deep --strict --verbose=2 "$app"

if [ "$mode" = --release ]; then
    signing=$(/usr/bin/codesign -dvv "$app" 2>&1)
    printf '%s\n' "$signing" | /usr/bin/grep -Fx "TeamIdentifier=$team"
    printf '%s\n' "$signing" | /usr/bin/grep -F "Authority=Developer ID Application:"
    scratch=$(mktemp -d)
    trap 'rm -rf "$scratch"' EXIT
    /usr/bin/ditto -c -k --keepParent "$app" "$scratch/wallet.zip"
    xcrun notarytool submit "$scratch/wallet.zip" --keychain-profile "$profile" --wait --output-format json > "$scratch/app.json"
    /usr/bin/plutil -extract status raw "$scratch/app.json" | /usr/bin/grep -Fx Accepted
    xcrun stapler staple "$app"
    xcrun stapler validate "$app"
fi

python -m dmgbuild -s "$scripts/wallet-dmg-settings.py" -D "app=$app" "SOVEREIGN Wallet" "$image"
if [ "$mode" = --release ]; then
    /usr/bin/codesign --sign "$identity" --timestamp "$image"
    xcrun notarytool submit "$image" --keychain-profile "$profile" --wait --output-format json > "$scratch/image.json"
    /usr/bin/plutil -extract status raw "$scratch/image.json" | /usr/bin/grep -Fx Accepted
    xcrun stapler staple "$image"
    xcrun stapler validate "$image"
    /usr/sbin/spctl -a -vv -t open --context context:primary-signature "$image"
fi
/usr/bin/hdiutil verify "$image"
