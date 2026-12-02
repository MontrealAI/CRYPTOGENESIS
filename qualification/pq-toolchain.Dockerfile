FROM scratch AS openssl-source
ADD --checksum=sha256:809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03 https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz /openssl.tar.gz

FROM docker.io/library/python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
# Match the signed snapshot used for the CometBFT qualification toolchain.
RUN set -eu; \
    temporary="$(mktemp -d)"; \
    trap 'rm -rf "$temporary"' EXIT; \
    chmod 0755 "$temporary"; \
    install -d -m 0755 "$temporary/lists"; \
    printf '%s\n' \
      'Types: deb' \
      'URIs: https://snapshot.debian.org/archive/debian/20261125T000000Z/' \
      'Suites: trixie' \
      'Components: main' \
      'Signed-By: /usr/share/keyrings/debian-archive-keyring.gpg' \
      'Check-Valid-Until: no' > "$temporary/pinned.sources"; \
    apt_snapshot() { \
        apt-get -o "Dir::Etc::sourcelist=$temporary/pinned.sources" \
          -o Dir::Etc::sourceparts=- -o "Dir::State::lists=$temporary/lists" \
          -o Acquire::AllowInsecureRepositories=false -o APT::Get::AllowUnauthenticated=false \
          -o Acquire::Retries=3 -o Acquire::https::Timeout=120 "$@"; \
    }; \
    apt_snapshot update; \
    inrelease="$temporary/lists/snapshot.debian.org_archive_debian_20261125T000000Z_dists_trixie_InRelease"; \
    digest=bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870; \
    printf '%s  %s\n' "$digest" "$inrelease" | sha256sum --check; \
    DEBIAN_FRONTEND=noninteractive apt_snapshot install -y --no-install-recommends \
      binutils=2.44-3 cmake=3.31.6-2 gcc=4:14.2.0-1 g++=4:14.2.0-1 \
      make=4.4.1-2 libseccomp2=2.6.0-2 perl; \
    test "$(gcc -dumpversion | cut -d . -f 1)" -ge 14; \
    install -d -m 0755 /opt/sovereign-pq; \
    install -m 0444 "$inrelease" /opt/sovereign-pq/debian-trixie.InRelease; \
    printf '%s  %s\n' "$digest" debian-trixie.InRelease > /opt/sovereign-pq/debian-snapshot.sha256; \
    LC_ALL=C dpkg-query -W -f '${db:Status-Abbrev}\t${binary:Package}\t${Version}\n' > "$temporary/packages"; \
    LC_ALL=C awk -F '\t' '$1 ~ /^ii / {print $2 "\t" $3}' "$temporary/packages" \
      | LC_ALL=C sort > /opt/sovereign-pq/system-packages.tsv; \
    test -s /opt/sovereign-pq/system-packages.tsv; \
    chmod 0444 /opt/sovereign-pq/debian-snapshot.sha256 /opt/sovereign-pq/system-packages.tsv
# The SHA-bound upstream release supplies both the CLI and libraries for new research builds.
COPY --chmod=0444 verify_toolchain_openssl.py /opt/sovereign-pq/verify_toolchain_openssl.py
RUN --mount=type=bind,from=openssl-source,source=/,target=/upstream,ro \
    set -eu; \
    source_dir="$(mktemp -d)"; \
    trap 'rm -rf "$source_dir"' EXIT; \
    tar -xzf /upstream/openssl.tar.gz -C "$source_dir" --strip-components=1; \
    cd "$source_dir"; \
    ./Configure no-tests shared --prefix=/usr/local --openssldir=/etc/ssl --libdir=lib -Wl,-rpath,/usr/local/lib; \
    make -j4 build_sw; make install_sw install_ssldirs; \
    printf '%s\n' /usr/local/lib > /etc/ld.so.conf.d/00-sovereign-openssl.conf; ldconfig; \
    env -i PATH=/usr/local/bin:/usr/bin:/bin /usr/local/bin/python3 -I /opt/sovereign-pq/verify_toolchain_openssl.py /usr/local; \
    sha256sum /upstream/openssl.tar.gz | cut -d ' ' -f 1 > /opt/sovereign-pq/openssl-source.sha256
COPY --chmod=0444 entry.py /opt/sovereign-pq/entry.py
USER 65532:65532
WORKDIR /lab
ENTRYPOINT ["/usr/local/bin/python3", "-I", "/opt/sovereign-pq/entry.py"]
