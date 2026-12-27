# Opens uploaded files and renders PDFs. Always run with --network none and no keys.
FROM debian:13-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libreoffice-writer-nogui fonts-liberation poppler-utils \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 sandbox
USER sandbox
WORKDIR /work
