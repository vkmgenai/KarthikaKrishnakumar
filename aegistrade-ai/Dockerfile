FROM node:22-slim AS codex-cli
ARG CODEX_CLI_VERSION=alpha
RUN npm install -g "@openai/codex@${CODEX_CLI_VERSION}"

FROM python:3.11-slim
WORKDIR /app
COPY --from=codex-cli /usr/local/bin/node /usr/local/bin/node
COPY --from=codex-cli /usr/local/lib/node_modules/@openai/codex /usr/local/lib/node_modules/@openai/codex
RUN ln -s /usr/local/lib/node_modules/@openai/codex/bin/codex.js /usr/local/bin/codex
COPY requirements-full.txt requirements-neural.txt requirements-market.txt requirements-evaluation.txt ./
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements-full.txt
COPY . .
ENV PYTHONPATH=/app
ENV AEGIS_DATA_DIR=/app/data
RUN mkdir -p /app/data
CMD ["uvicorn","app.api:app","--host","0.0.0.0","--port","8000"]
