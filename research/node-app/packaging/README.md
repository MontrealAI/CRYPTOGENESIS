# Offline reader · engineering builds only / Versions de développement

**Unsigned TEST.** For isolated engineering only. Volunteers should wait for an authenticated release.
**TEST non signé.** Réservé aux essais en environnement isolé. Attendez une version authentifiée avant de participer.

## Package a reviewed standalone page

From this directory on an amd64 Linux build host with Python 3.12.16, dpkg-deb 1.22.22, dpkg, sha256sum and desktop-file-validate, run as an ordinary user. Supply the generated self-contained page, never the UI template. Use a new output directory each time.

```sh
python3 -B check.py /path/to/generated/index.html
python3 -B build.py /path/to/generated/index.html /path/to/new-output
```

Optional `--source-commit` records the full 40-character revision as declared by the caller. The source identity needs independent verification. The builder makes no network calls. The identical HTML bytes go into all three outputs.

| Target | Output and scope |
| --- | --- |
| Ubuntu 24.04 LTS x86-64 | Unsigned amd64 development .deb, localized launcher and SVG icon. Its only action is to ask xdg-open to open a local HTML file in the default browser. |
| macOS arm64 + x86-64 | Build inputs only. On a Mac with an approved Xcode toolchain, run `sh build-mac.sh` inside the extracted source directory. Check both architectures. The launcher hands the local file to Launch Services and terminates. |
| Windows x64 | Build inputs only. With an approved WiX v4 toolchain on Windows, run `wix build -arch x64 reader.wxs -o Reader-TEST-UNSIGNED.msi` inside the extracted directory. The per-user Start menu shortcut uses the HTML file association. |

No installer script, autostart entry, private service, IPFS daemon, validator or application update channel. Close the reader tab to end this session. No resident mirror exists. Browser-managed preferences can outlast uninstall. Removing the Ubuntu package removes its three files and leaves previous NODE data alone. No automatic migration or deletion of legacy stores. The default browser must be able to open local files, support the verifier and permit any required browser storage. Test the stock Ubuntu browser under its normal confinement. A blocked file or wrong association is a failed target test. Do not relax desktop protections.

## What the checks establish

The check builds twice, compares all bytes, checks SHA-256 lists, inspects the two input archives and checks the Ubuntu file list, modes and original root ownership. It installs and purges the same .deb in a disposable dpkg root with fixture xdg-utils metadata and per-path ownership overrides for an unprivileged test. A legacy sentinel must survive. The elapsed time excludes the browser, download, graphical installer and any real dependency resolution.

The CycloneDX inventory covers the installed files and external runtime requirements. The HTML is one opaque input here. Its internal dependency inventory and generation must be audited separately. The unsigned in-toto statement records input and output digests and local tool versions. A local build does not establish authenticated provenance, update protection or any SLSA level.

Publication requires separate qualified platform builds, an independent trusted signing path, tested rotation and revocation, authenticated update and rollback protection, real machine install/open/uninstall checks and field acceptance. Use existing authorized C$0 resources only. macOS needs an authorized Developer ID and notarization path. Windows needs a trusted code-signing path. Ubuntu needs approved authenticated distribution metadata and an installation route the stock desktop trusts. No public release is created here.
