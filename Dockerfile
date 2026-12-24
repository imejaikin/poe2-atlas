FROM node:22-bookworm-slim AS ui
WORKDIR /src
COPY web/package*.json web/
RUN npm --prefix web ci --ignore-scripts --no-audit --no-fund
COPY web web
RUN npm --prefix web run build

FROM python:3.13-slim AS package
WORKDIR /src
COPY pyproject.toml README.md LICENSE NOTICE.md ./
COPY web/THIRD_PARTY_NOTICES.txt web/
COPY poe2_atlas poe2_atlas
COPY --from=ui /src/poe2_atlas/web-dist poe2_atlas/web-dist
RUN pip wheel --no-cache-dir --no-deps . -w /dist

FROM python:3.13-slim
COPY --from=package /dist /dist
RUN pip install --no-cache-dir /dist/*.whl fastapi uvicorn 'pydantic>=2.7,<3' opentelemetry-sdk opentelemetry-exporter-otlp-proto-http
COPY ops/demo.py /demo.py
ENV HOME=/tmp
USER 65532:65532
EXPOSE 8765
ENTRYPOINT ["python","-I","-B","/demo.py"]
