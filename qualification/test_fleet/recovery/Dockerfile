FROM docker.io/library/python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
RUN apt-get update && apt-get install -y --no-install-recommends openssl libsodium23 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: cryptography==50.0.0
WORKDIR /opt/drill
COPY cryptogenesis/ ./cryptogenesis/
COPY qualification/ ./qualification/
COPY research/genesis_test/browser_visitor_service/ ./visitor/
USER 65532:65532
ENTRYPOINT ["/usr/bin/env","-i","PATH=/usr/local/bin:/usr/bin:/bin","PYTHONPATH=/opt/drill:/opt/drill/visitor","CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3","CRYPTOGENESIS_LIBSODIUM=/usr/lib/x86_64-linux-gnu/libsodium.so.23","python3","-PB","-m","qualification.test_fleet.recovery.offline"]
