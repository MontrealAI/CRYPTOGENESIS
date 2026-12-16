FROM node:24.24.0-bookworm AS runtime
FROM python:3.12-trixie
COPY --from=runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=runtime /usr/local/lib/node_modules/npm /opt/npm
RUN apt-get update && apt-get install -y --no-install-recommends libsodium23 unzip xz-utils util-linux fonts-liberation libnss3 libatk-bridge2.0-0 libx11-6 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 libcups2t64 libpango-1.0-0 libcairo2 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir aiohttp==3.14.5 cryptography==50.0.0 wasmtime==51.0.0 playwright==1.62.0
WORKDIR /opt/browser
RUN node /opt/npm/bin/npm-cli.js install --ignore-scripts --no-audit --no-fund @sparticuz/chromium@158.0.1 && node --input-type=module -e "import c from '@sparticuz/chromium'; console.log(await c.executablePath())" && chmod 755 /tmp/chromium
ENV CHROMIUM=/tmp/chromium
