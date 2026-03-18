FROM python:3.12-slim

RUN apt-get update && \
    apt-get install -y --no-install-recommends curl gnupg build-essential && \
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY package.json ./package.json
RUN npm install --production
RUN node node_modules/@reclaimprotocol/zk-fetch/scripts/download-files || echo "ZK files download skipped (non-fatal)"

COPY auditor_node/ ./auditor_node/
COPY skills/ ./skills/

ENV NODE_OPTIONS="--max-old-space-size=4096"
ENV NODE_PATH="/app/node_modules"

EXPOSE 8002

HEALTHCHECK --interval=10s --timeout=5s --retries=3 \
    CMD curl -f http://localhost:8002/health || exit 1

CMD ["python", "-m", "uvicorn", "auditor_node.server:app", "--host", "0.0.0.0", "--port", "8002"]