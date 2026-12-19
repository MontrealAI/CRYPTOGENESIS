# TEST desktop review · amd64

[Start Here / Commencer ici](START-HERE.md) · [Field prerequisites](../desktop/FIELD.md)

Private unsigned build. No installer scripts, system service, wallet import, public sharing or automatic start. The npm node-linux-x64 24.24.0 executable and license are digest checked. App preview and management use different loopback origins. Stop serving before quitting. If a session is interrupted, close the NODE process and reopen the application. Verify history again, then check and repair the saved copy. Keep the prior package and user data if verification fails. Do not reset or copy validator or wallet data.

## Reproduce

Follow the [application build](../../genesis_test/join/native/multiuser/live/continuous/mesh/passage/retention/application/README.md) through the two CAR comparisons in the same shell. Preserve the absolute D variable and change to research/node-app/ubuntu in this checkout. Use dpkg-deb 1.22.22, desktop-file-utils, Playwright and an unprivileged disposable account. Allow several GiB of free storage and RAM for the browser and staging. Run only on fresh paths.

~~~sh
npm pack node-linux-x64@24.24.0 --ignore-scripts --pack-destination "$D"
tar -C "$D" -xf "$D/node-linux-x64-24.24.0.tgz" package/bin/node package/LICENSE
build_review() {
  python -I -B make.py "$D/one" "$D/static" "$D/package" "$D/base/private" "$D/$1.deb" "0.2.0~test$2"
}
build_review prior 1
build_review candidate 2
build_review repeat 2
cmp "$D/candidate.deb" "$D/repeat.deb"
sha256sum "$D/candidate.deb"
python -I -B lifecycle.py "$D/prior.deb" "$D/candidate.deb" "$D/base/private/chromium"
~~~

Expected review artifact SHA-256 872417c6486d2b504ee8d1d65e3b983db2a0e8e2f48b1c945c2b1fe574ba8334, 109685430 bytes. CAR SHA-256 83831e4a944b2a85952746c538b7b2d0b068af91cb0ecf50e5d2ddae90d7f6dc. These checks identify bytes only. The fixture uses test authorization. Never distribute it as an authenticated official application.

The empty dpkg database simulates ownership and ignores dependencies. Both versions use the same payload with distinct control versions. The test invokes the installed runtime directly. Ubuntu graphical installation, launcher, removal, real upgrade from an earlier installed release and independent verification of signed release bytes remain field checks. On a clean Ubuntu 24.04 desktop repeat the bilingual guide offline, including reopening after serving, verify that no service starts automatically, uninstall and confirm pre-existing NODE data is unchanged. Do not use an operator workstation for this test.
