# Installed validator image inventory

`validator-image.cdx.json` is a CycloneDX 1.6 inventory of one rebuilt Linux amd64 validator image. The generator binds the archive's SHA-256, its OCI manifest digest, the loaded Docker image config ID, and the embedded Git revision. It reads the Debian package database from inside that image. Installed package names, versions and architectures come from `dpkg-query` and retain Debian versions, including epochs and distribution updates. [CycloneDX 1.6](https://cyclonedx.org/docs/1.6/json/) · [Debian dpkg-query manual](https://manpages.debian.org/trixie/dpkg/dpkg-query.1.en.html)

Three separate entries capture installation inputs outside the Debian database.

| Component | Evidence |
| --- | --- |
| CPython | The `/usr/local` runtime's full version, resolved executable path and executable SHA-256. |
| External libsodium | The pinned `libsodium23` Debian package version and source SHA-256, plus the verified installed `.so` path and SHA-256. The image copies this library into `/opt/node-runtime` without adding it to Debian's package database. |
| CRYPTOGENESIS validator | The `/app/cryptogenesis` installation path and the exact Git revision checked against the OCI image label. |

To generate the inventory from the double-built image, load the rebuilt archive and inspect it by immutable config ID.

```sh
scratch="$(mktemp -d)"
gzip -dc image-output/validator.oci.tar.gz > "$scratch/validator.oci.tar"
skopeo copy "oci-archive:$scratch/validator.oci.tar" docker-daemon:sovereign-validator:verified
rm -r "$scratch"
validator_id="$(docker image inspect --format '{{.Id}}' sovereign-validator:verified)"
python3 -m qualification.image_inventory \
  --image "$validator_id" \
  --revision "$(git rev-parse HEAD)" \
  --archive image-output/validator.oci.tar.gz \
  --output image-output/validator-image.cdx.json
```

The probe runs with a nonroot UID, no network, no capabilities and a read-only image. The output is an installed package inventory with explicit exceptions and identifies the exact OCI archive. It does not enumerate statically linked constituents, transient build tools, or every file, and it supplies no vulnerability verdict. The source release's separate SBOM describes the build host's direct runtime and qualification tools. [Image build and libsodium pin](../deploy/build-validator-image.sh) · [Inventory generator](../qualification/image_inventory.py)
