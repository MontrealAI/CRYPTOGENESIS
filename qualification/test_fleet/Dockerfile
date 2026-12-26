FROM docker.io/library/python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604
WORKDIR /opt/supervisor
COPY --chmod=0444 operator_service.py index.html app.js app.css ./
RUN mkdir /state && chown 65532:65532 /state
USER 65532:65532
ENTRYPOINT ["python3","-ISB","/opt/supervisor/operator_service.py"]
