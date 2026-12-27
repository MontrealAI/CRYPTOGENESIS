FROM python@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    qemu-system-x86 seabios linux-image-amd64 kmod busybox-static cpio xz-utils zstd \
    e2fsprogs openssl libsodium23 && rm -rf /var/lib/apt/lists/*
WORKDIR /lab
COPY *.whl .
RUN python3 -Im pip install --only-binary=:all: --disable-pip-version-check --no-cache-dir cryptography==50.0.0 && \
    python3 -Im pip install --no-deps --no-index --no-compile ./*.whl
COPY *.py kernel.sh ./
ENV CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3 CRYPTOGENESIS_LIBSODIUM=/usr/lib/x86_64-linux-gnu/libsodium.so.23
RUN bash kernel.sh && chmod -R a+rX /lab
USER 65534:65534
ENTRYPOINT ["/usr/local/bin/python3","-IBu","/lab/driver.py"]
