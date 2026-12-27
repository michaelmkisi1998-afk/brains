"""Loads the API and the worker with only the packages the live server has.

Run by the checks without the test tools, because those can hide a missing package.
"""

import openapi as openapi  # Gives stand-in settings, then loads the whole API.
import worker

# Loads the Redis parts too, but does not connect.
worker.app.connection().get_transport_cls()  # pyright: ignore[reportUnknownMemberType]
