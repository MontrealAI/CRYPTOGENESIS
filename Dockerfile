FROM debian:trixie-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 openssl libsodium23 git make \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY . .
CMD ["make", "testnet"]
