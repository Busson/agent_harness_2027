# Module 10: the support agent in a container, under the AgentCore Runtime contract
# (POST /invocations and GET /ping on port 8080).
#
# Build from source/, because the app uses common/ and the agent from module 9:
#   docker build -f module_10/Dockerfile -t support .
#   docker run -p 8080:8080 -e STRANDS_MODEL -e OPENAI_API_KEY support
#
# Not built during the preparation of this edition (Docker was not available on the machine).
# The AgentCore Runtime requires an ARM64 image: use docker buildx build --platform linux/arm64.

FROM python:3.12-slim

WORKDIR /app
COPY module_10/requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

COPY common/ common/
COPY module_9/subagents/ module_9/subagents/
COPY module_10/ module_10/

# Sessions and spans on the container's disk disappear when it is replaced. In production, replace
# FileSessionManager with S3SessionManager (or with AgentCore memory) and send the
# spans via OTLP: OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318
ENV PYTHONUNBUFFERED=1 DOCKER_CONTAINER=1

RUN useradd --create-home agent && mkdir -p module_10/output_data && chown -R agent module_10/output_data
USER agent

EXPOSE 8080
CMD ["python", "-m", "module_10.app"]
