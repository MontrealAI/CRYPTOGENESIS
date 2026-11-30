FROM docker.io/library/python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
ARG REVISION
LABEL org.opencontainers.image.revision=$REVISION
COPY app/ /app/
COPY runtime/ /opt/node-runtime/
COPY --chown=10001:10001 data/ /data/
ENV PYTHONPATH=/app PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CRYPTOGENESIS_LIBSODIUM=/opt/node-runtime/libsodium.so.23.3.0
USER 10001:10001
WORKDIR /data
ENTRYPOINT ["python","-m","cryptogenesis"]
CMD ["doctor"]
