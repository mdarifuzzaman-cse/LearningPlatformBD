"""
Minimal .env file loader.

Reads KEY=VALUE pairs from a file and injects them into
os.environ without overriding variables that are already set.

Usage (in settings.py, before reading configuration):
    from .env import load_env
    load_env(BASE_DIR / ".env")

No third-party dependency required.
"""

import os

from pathlib import Path


def load_env(path):
    """
    Load a .env file into os.environ.

    - Lines starting with # are comments.
    - Values may optionally be wrapped in single or double quotes.
    - Existing environment variables take precedence.
    """

    path = Path(path)

    if not path.exists():

        return False

    with open(path, encoding="utf-8") as file:

        for raw_line in file:

            line = raw_line.strip()

            if not line or line.startswith("#"):

                continue

            if "=" not in line:

                continue

            key, _, value = line.partition("=")

            key = key.strip()

            value = value.strip()

            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):

                value = value[1:-1]

            if key and key not in os.environ:

                os.environ[key] = value

    return True
