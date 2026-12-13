# 模块 10：符合 AgentCore Runtime 契约的容器化支持智能体
#（在端口 8080 上提供 POST /invocations 和 GET /ping）。
#
# 从 source/ 构建，因为应用使用 common/ 和模块 9 的智能体：
#   docker build -f module_10/Dockerfile -t support .
#   docker run -p 8080:8080 -e STRANDS_MODEL -e OPENAI_API_KEY support
#
# 本版准备过程中未构建（机器上没有 Docker）。
# AgentCore Runtime 要求 ARM64 镜像：使用 docker buildx build --platform linux/arm64。

FROM python:3.12-slim

WORKDIR /app
COPY module_10/requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

COPY common/ common/
COPY module_9/subagents/ module_9/subagents/
COPY module_10/ module_10/

# 容器被替换时，磁盘上的会话和 spans 会消失。在生产环境中，将
# FileSessionManager 替换为 S3SessionManager（或使用 AgentCore 的内存），并通过 OTLP 发送
# spans：OTEL_EXPORTER_OTLP_ENDPOINT=http://collector:4318
ENV PYTHONUNBUFFERED=1 DOCKER_CONTAINER=1

RUN useradd --create-home agent && mkdir -p module_10/output_data && chown -R agent module_10/output_data
USER agent

EXPOSE 8080
CMD ["python", "-m", "module_10.app"]
