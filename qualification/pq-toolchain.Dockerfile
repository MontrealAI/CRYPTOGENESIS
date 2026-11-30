FROM docker.io/library/python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
RUN apt-get update && apt-get install -y --no-install-recommends \
    binutils cmake gcc g++ make libssl-dev libseccomp2 openssl \
    && test "$(gcc -dumpversion | cut -d . -f 1)" -ge 14 \
    && rm -rf /var/lib/apt/lists/*
COPY --chmod=0444 entry.py /opt/sovereign-pq/entry.py
USER 65532:65532
WORKDIR /lab
ENTRYPOINT ["/usr/local/bin/python3", "-I", "/opt/sovereign-pq/entry.py"]
