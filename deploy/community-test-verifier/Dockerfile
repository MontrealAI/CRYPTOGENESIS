# Inactive artifact verifier only; no chain runtime or network services.
FROM docker.io/library/python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
WORKDIR /app
COPY --chmod=0444 verify.py /app/verify.py
USER 65532:65532
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "-I", "/app/verify.py"]
CMD ["/inputs"]
