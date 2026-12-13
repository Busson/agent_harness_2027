# Módulo 10: o agente de suporte num contêiner, no contrato do AgentCore Runtime
# (POST /invocations e GET /ping na porta 8080).
#
# Construa a partir de source/, porque o app usa comum/ e o agente do módulo 9:
#   docker build -f modulo_10/Dockerfile -t suporte .
#   docker run -p 8080:8080 -e STRANDS_MODEL -e OPENAI_API_KEY suporte
#
# Não construído na preparação desta edição (não havia Docker na máquina).
# O AgentCore Runtime pede imagem ARM64: use docker buildx build --platform linux/arm64.

FROM python:3.12-slim

WORKDIR /app
COPY modulo_10/requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

COPY comum/ comum/
COPY modulo_9/subagentes/ modulo_9/subagentes/
COPY modulo_10/ modulo_10/

# Sessões e spans no disco do contêiner somem quando ele é trocado. Em produção, troque
# o FileSessionManager por S3SessionManager (ou pela memória do AgentCore) e mande os
# spans por OTLP: OTEL_EXPORTER_OTLP_ENDPOINT=http://coletor:4318
ENV PYTHONUNBUFFERED=1 DOCKER_CONTAINER=1

RUN useradd --create-home agente && mkdir -p modulo_10/saida && chown -R agente modulo_10/saida
USER agente

EXPOSE 8080
CMD ["python", "-m", "modulo_10.app"]
