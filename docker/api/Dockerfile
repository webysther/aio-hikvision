# The page of a device in a browser, as ESPHome's web_server shows one: `python -m aiohikvision api`,
# with a copy of ESPHome's page (esphome-webserver, version 2, MIT) built here, so the browser loads
# nothing from elsewhere. Built from the root of the repository:
#
#   docker build -f docker/api/Dockerfile -t aiohikvision-api .
#   docker run --rm -p 8080:8080 aiohikvision-api
#
# then open http://localhost:8080 and connect a device. To connect one at start, and to let the page
# change it:
#
#   docker run --rm -p 8080:8080 -e AIOHIKVISION_PASSWORD=... aiohikvision-api <address> --allow-writes
#
# The events through port 8000 (--sdk) and the discovery of devices need the network of the host on
# Linux: --network host, without -p.

# ESPHome's page, at the commit the patch was written for: the patch changes only the section of its
# updates, which becomes the one of the report and the log, and where its logo leads.
FROM node:22-alpine AS www
ARG ESPHOME_WEBSERVER_COMMIT=58cf5ea02bdb5e88ffeaa939bbeb54861b2b30ae
RUN apk add --no-cache git
WORKDIR /esphome-webserver
RUN git init -q . \
    && git remote add origin https://github.com/esphome/esphome-webserver.git \
    && git fetch -q --depth 1 origin "$ESPHOME_WEBSERVER_COMMIT" \
    && git checkout -q FETCH_HEAD
COPY docker/api/esphome-webserver.patch /tmp/
RUN git apply /tmp/esphome-webserver.patch \
    && npm ci --ignore-scripts --no-audit --no-fund \
    && cd packages/v2 \
    && npx vite build --emptyOutDir

FROM python:3.13-slim
WORKDIR /aiohikvision
COPY pyproject.toml README.md CHANGELOG.md LICENSE ./
COPY src ./src
RUN pip install --no-cache-dir ".[api,sdk,rtsp,cloud]" && rm -rf /aiohikvision
WORKDIR /
COPY --from=www /esphome-webserver/_static/v2/index.html /esphome-webserver/_static/v2/www.js /www/
COPY docker/api/logo.png /www/
ENV AIOHIKVISION_WWW=/www PYTHONUNBUFFERED=1
EXPOSE 8080
USER nobody
ENTRYPOINT ["python", "-m", "aiohikvision", "api", "--listen", "0.0.0.0"]
