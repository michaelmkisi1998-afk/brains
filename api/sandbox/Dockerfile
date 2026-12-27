# Opens uploaded files and renders PDFs. Always run with --network none and no keys.
FROM debian:13-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      libreoffice-writer-nogui fonts-liberation poppler-utils \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 sandbox
# The virus list is not in the image. It lives in a volume that "npm run virus-list" refreshes.
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 clamav clamav-freshclam ca-certificates \
 && rm -rf /var/lib/apt/lists/* /var/lib/clamav/* \
 && chown sandbox:sandbox /var/lib/clamav \
 && printf '%s\n' 'DatabaseDirectory /var/lib/clamav' 'DatabaseOwner sandbox' \
      'DatabaseMirror database.clamav.net' 'Foreground yes' > /etc/freshclam-brains.conf
COPY check_file.py /opt/check_file.py
USER sandbox
WORKDIR /work
