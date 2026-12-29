# Linux AMD64 conformance image, pinned to the #424 validator base.
# Use a clean build context containing only the TEST sources, RC9 wheel and
# the four compute files from the same authenticated NODE distribution.
FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS base
RUN apt-get update && apt-get install -y --no-install-recommends openssl libsodium23 libseccomp2 \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o 10001 -g 10001 -m 0700 /var/lib/sovereign /var/lib/wrapping /exchange

FROM base AS build
WORKDIR /build
COPY --chmod=0444 compute/install_compute.py compute/verify_profiles.py compute/prague-linux-x64.txt compute/fork-linux-x64.txt compute/
COPY --chmod=0444 cryptogenesis_omega_constitutional_test-8.8.8rc9-py3-none-any.whl ./
# Authenticate inputs before they can select dependencies or run any code.
RUN printf '%s\n' \
    '785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa  cryptogenesis_omega_constitutional_test-8.8.8rc9-py3-none-any.whl' \
    '3962c2a286c0f4eb4312bb70ebcf65242cbfaa817e302f8030d82fe5e80da12b  compute/install_compute.py' \
    '2a7eac7f12bac743ced760bbb57bec0e29208dc5200eb5c5d6ccce0d348edf5c  compute/verify_profiles.py' \
    '793f2fc8384d5d64dcfcec13e12dd6c097adf096a790e068cb17b2fbdbe46d68  compute/prague-linux-x64.txt' \
    '54972dc155f56f377b4c0e6071ceb3be68d4e9f4134fc1b18d6cf6b23ee877bb  compute/fork-linux-x64.txt' \
    | sha256sum -c - \
    && printf '%s\n' 'pip==26.3 --hash=sha256:f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13' > pip.txt \
    && printf '%s\n' 'cryptography==51.0.0 --hash=sha256:f757462a434cacd8ce84f669b6ff375bf4dcf15588bbba66fa8fd0ddb8b6483d' > aes.txt \
    && python3 -Im pip install --disable-pip-version-check --only-binary=:all: --no-deps --require-hashes -r pip.txt \
    && python3 -Im pip download --disable-pip-version-check --only-binary=:all: --no-deps --require-hashes -d /aes -r aes.txt \
    && for lock in compute/*-linux-x64.txt; do \
         python3 -Im pip download --disable-pip-version-check --only-binary=:all: --no-deps --require-hashes -d /cache -r "$lock" || exit 1; \
       done
# The upstream installer separates the two EELS versions and checks four
# execution cases. Its private install must be readable by the runtime UID.
RUN --network=none python3 -IB compute/install_compute.py ./*.whl /cache /opt/runtime \
    && python3 -Im pip --python /opt/runtime/bin/python3 install --no-index --find-links=/aes --only-binary=:all: --no-deps --no-compile --require-hashes -r aes.txt \
    && python3 -Im pip --python /opt/runtime/bin/python3 check \
    && chmod -R a+rX,go-w /opt/runtime
COPY --chmod=0444 *.py /build/newnet/
RUN --network=none python3 -IB /build/newnet/prepare.py ./*.whl /opt/experiment \
    && cp -r /build/newnet /opt/experiment/newnet \
    && chmod -R a+rX,go-w /opt/experiment

FROM base
COPY --from=build /opt/runtime /opt/runtime
COPY --from=build /opt/experiment /opt/experiment
ENV PATH=/opt/runtime/bin:$PATH
WORKDIR /opt/experiment
USER 10001:10001
RUN --network=none python3 -B -s -c "from pathlib import Path; from cryptography.hazmat.primitives.ciphers.aead import AESGCM; import cryptogenesis.ledger as ledger; from cryptogenesis.crypto import OpenSSLCrypto; from sovereign_compute.isolated_vm import probe; assert Path(ledger.__file__).resolve() == Path('/opt/experiment/cryptogenesis/ledger.py'); print(OpenSSLCrypto().version, probe())"
ENTRYPOINT ["/opt/runtime/bin/python3", "-B", "-s", "-m", "newnet.node"]
