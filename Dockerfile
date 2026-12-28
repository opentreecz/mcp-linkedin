FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a

# Release builds pass the tag version; local builds use this placeholder.
ARG VERSION=0.0.0.dev0

LABEL org.opencontainers.image.title="mcp-linkedin" \
      org.opencontainers.image.description="MCP server for a LinkedIn profile (official APIs)" \
      org.opencontainers.image.source="https://github.com/opentreecz/mcp-linkedin" \
      org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.version="${VERSION}"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin mcp

COPY pyproject.toml README.md LICENSE ./
COPY src/ ./src/
RUN SETUPTOOLS_SCM_PRETEND_VERSION="${VERSION}" pip install --no-cache-dir --no-deps . \
    && rm -rf /app/build /app/src

USER 10001

EXPOSE 8000

ENTRYPOINT ["mcp-linkedin"]
CMD ["--transport", "stdio"]
