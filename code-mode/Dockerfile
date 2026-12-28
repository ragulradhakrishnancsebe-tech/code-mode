# Runs the Code Mode server. The model's code runs in FastMCP's Monty sandbox
# inside the server.
FROM node:24-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS node

FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

# Node.js runs the Playwright and filesystem servers.
COPY --from=node /usr/local/bin/ /usr/local/bin/
COPY --from=node /usr/local/lib/node_modules/ /usr/local/lib/node_modules/

RUN useradd --create-home app && install --directory --owner=app /workspace

# The programs that mcp.json starts, and the browser that Playwright drives.
RUN npm install --global \
        @playwright/mcp@0.0.88 \
        @modelcontextprotocol/server-filesystem@2.6.0 \
    && PLAYWRIGHT=/usr/local/lib/node_modules/@playwright/mcp/node_modules/playwright-core/cli.js \
    && node $PLAYWRIGHT install-deps chromium \
    && su app -c "node $PLAYWRIGHT install --no-shell chromium" \
    && rm -rf /var/lib/apt/lists/* /root/.npm

# For the firewall in docker/start.sh.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends iproute2 nftables \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --requirement requirements.txt
COPY mcp.json .
COPY src ./src
COPY --chmod=755 docker/start.sh .

# Chromium's own sandbox does not work in a default container, so the container
# is the barrier around the browser.
ENV PYTHONPATH=/app/src \
    CODE_MODE_CONFIG=/app/mcp.json \
    CODE_MODE_WORKSPACE=/workspace \
    PLAYWRIGHT_MCP_BROWSER=chromium \
    PLAYWRIGHT_MCP_SANDBOX=false

USER app
EXPOSE 8000
ENTRYPOINT ["python", "-m", "code_mode"]
