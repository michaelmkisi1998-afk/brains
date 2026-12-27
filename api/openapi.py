"""Prints the API contract, from which the web app's client is made."""

import json
import os
import sys

NEEDED = {
    "ENVIRONMENT": "local",
    "WEB_ADDRESS": "http://localhost:3000",
    "DATABASE_URL": "postgresql+psycopg://nobody@localhost/none",
    "REDIS_URL": "redis://localhost",
    "ENCRYPTION_KEY": "none",
    "SCHEDULE_SECRET": "none",
    "MAIL_URL": "smtp://localhost:1",
    "MAIL_FROM": "none",
    "TRUSTED_PROXIES": "0",
}
os.environ |= {f"BRAINS_{name}": value for name, value in NEEDED.items()}

from main import app  # noqa: E402

sys.stdout.write(json.dumps(app.openapi()))
