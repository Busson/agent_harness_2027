# Módulo 10: el agente de soporte en un contenedor, bajo el contrato del AgentCore Runtime
# (POST /invocations y GET /ping en el puerto 8080).
#
# Constrúyelo a partir de source/, porque la app usa comun/ y el agente del módulo 9:
#   docker build -f modulo_10/Dockerfile -t soporte .
#   docker run -p 8080:8080 -e STRANDS_MODEL -e OPENAI_API_KEY soporte
#
# No se construyó durante la preparación de esta edición (no había Docker en la máquina).
# AgentCore Runtime requiere una imagen ARM64: usa docker buildx build --platform linux/arm64.

FROM python:3.12-slim

WORKDIR /app
COPY modulo_10/requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

COPY comun/ comun/
COPY modulo_9/subagentes/ modulo_9/subagentes/
COPY modulo_10/ modulo_10/

# Las sesiones y los spans en el disco del contenedor desaparecen cuando se reemplaza. En producción, reemplaza
# FileSessionManager por S3SessionManager (o por la memoria de AgentCore) y envía los
# spans mediante OTLP: OTEL_EXPORTER_OTLP_ENDPOINT=http://colector:4318
ENV PYTHONUNBUFFERED=1 DOCKER_CONTAINER=1

RUN useradd --create-home agente && mkdir -p modulo_10/salida && chown -R agente modulo_10/salida
USER agente

EXPOSE 8080
CMD ["python", "-m", "modulo_10.app"]
