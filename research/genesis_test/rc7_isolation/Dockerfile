FROM docker.io/library/python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends openssl libsodium23 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: cryptography==50.0.0 \
    && python -IB -c 'import sys,ssl; assert sys.version_info[:2]==(3,12) and ssl.OPENSSL_VERSION_INFO >= (3,5)' \
    && install -d -m 0700 -o 65532 -g 65532 /custody/state /old/pipes /new/pipes
COPY cryptogenesis/ /opt/source/cryptogenesis/
COPY qualification/ /opt/source/qualification/
COPY guardian.py validate.py /opt/lab/
RUN chmod -R a+rX /opt/source /opt/lab
USER 65532:65532
ENTRYPOINT ["/usr/bin/env","-i","PATH=/usr/local/bin:/usr/bin:/bin","HOME=/tmp","CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3","CRYPTOGENESIS_LIBSODIUM=/usr/lib/x86_64-linux-gnu/libsodium.so.23","python3","-IB","/opt/lab/guardian.py"]
