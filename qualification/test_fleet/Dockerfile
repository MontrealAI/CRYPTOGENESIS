ARG BASE
FROM ${BASE}
WORKDIR /opt/supervisor
COPY operator_service.py index.html app.js app.css ./
RUN mkdir /state && chown 65532:65532 /state
USER 65532:65532
ENTRYPOINT ["python3","-ISB","/opt/supervisor/operator_service.py"]
