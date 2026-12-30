# Opens uploaded files and renders PDFs. Always run with --network none and no keys.
# Build it from api/, so that the reader is the same code everywhere: npm run virus-list
FROM debian:13-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979 AS packages
RUN apt-get update && apt-get install -y --no-install-recommends python3-pip ca-certificates
COPY sandbox/requirements.txt /
RUN pip install --no-cache-dir --no-deps --require-hashes --only-binary :all: \
      --target /opt/packages -r /requirements.txt

FROM debian:13-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979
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
# For reading Word and PDF files, and scans in English and Swahili. The two fonts have the same
# letter widths as Calibri and Cambria, so pages break where they do in Word.
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      python3-lxml python3-pydantic python3-pil python3-cryptography python3-charset-normalizer \
      tesseract-ocr tesseract-ocr-eng tesseract-ocr-swa tesseract-ocr-osd \
      fonts-crosextra-carlito fonts-crosextra-caladea \
 && rm -rf /var/lib/apt/lists/*
COPY --from=packages /opt/packages /opt/packages
COPY sandbox/check_file.py /opt/check_file.py
COPY sandbox/*.py /opt/brains/sandbox/
COPY modules/documents/reader.py modules/documents/schemas.py /opt/brains/modules/documents/
USER sandbox
WORKDIR /work
