"""Every limit of field work. Each refusal tells the phone to send less or later, never to give up.

The phone learns these from /sync/me, so that it can stay inside them.
"""

from datetime import timedelta

from core.files import MOST_BYTES

LATE_DAYS = 14
"""How long finished records may still arrive after an operator or a phone was stopped."""
LATE = timedelta(days=LATE_DAYS)

CODE_LETTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
"""Without 0 and O, or 1, I and L, which look alike."""
CODE_LENGTH = 10
CODE_LIFE = timedelta(days=7)
WRONG_CODES_AN_HOUR = 300
"""From one place. Only wrong ones count. Thousands of people can share the address of one mobile
network, and there are 800 million million codes, so a low limit would only stop honest people."""

MOST_OPERATORS = 200
"""In one study."""

MOST_RECORDS = 50
"""In one batch."""
MOST_RECORD_BYTES = 400 * 1024
"""One record as text. JSON inside JSON grows to twice its size at most, so it always fits in one
request (BIGGEST_BODY in core/requests.py)."""
MOST_ANSWERS_IN_GROUPS = 20_000
"""Rows times questions, all groups of a record together. A row with nothing in it is three letters
to send, and each question in it is work here."""
MOST_FILES_IN_RECORD = 500
MOST_FAULTS = 200
"""That are written down for one record. After that it only says that there are more."""
MOST_RECORDS_A_DAY = 5_000
MOST_RECORD_BYTES_A_DAY = 100 * 1024 * 1024
"""Both for one operator, with everything that was sent."""

MOST_MEDIA_BYTES = MOST_BYTES
"""One photo, sound or file. The most for a day is in core/files.py."""
