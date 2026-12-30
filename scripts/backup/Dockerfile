# The nightly backup, and the way back. It holds no code or setting of the app.
# Build it from the top folder: docker build --file scripts/backup/Dockerfile .
# The version must never be older than the live Postgres, or pg_dump refuses.
FROM postgres:18-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5
RUN apk add --no-cache curl \
 && wget -qO /tmp/age.tar.gz \
      https://github.com/FiloSottile/age/releases/download/v1.4.0/age-v1.4.0-linux-amd64.tar.gz \
 && echo "63d2f666efd5456eff86c956449ecb322f2b6eb6c5a5af4714ebb318650867cd  /tmp/age.tar.gz" \
      | sha256sum -c - \
 && tar -xzf /tmp/age.tar.gz -C /usr/local/bin --strip-components=1 age/age age/age-keygen \
 && rm /tmp/age.tar.gz
COPY scripts/backup/*.sh /opt/backup/
USER postgres
WORKDIR /tmp
ENTRYPOINT []
CMD ["sh", "/opt/backup/backup.sh"]
