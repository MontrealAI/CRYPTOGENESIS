ARG PYTHON_IMAGE=python:3.14-slim-trixie
FROM ${PYTHON_IMAGE}
RUN apt-get update && apt-get install -y --no-install-recommends openssl libsodium23 git \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 genesis
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY cryptogenesis /app/cryptogenesis
USER genesis
WORKDIR /data
ENV PYTHONPATH=/app
ENTRYPOINT ["python", "-m", "cryptogenesis"]
CMD ["doctor"]
