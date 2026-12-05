"""Application copy translations for static templates and server-generated catalog text.

The language is a server-wide setting, not derived from request headers, so OPDS feeds and
versioned stylesheets can be cached safely and all clients see a consistent catalog.
"""
import json
import hashlib
import os
import re
from pathlib import Path

_CATALOG = Path(__file__).with_name("translations.json").read_bytes()
_TRANSLATIONS = json.loads(_CATALOG)
CATALOG_VERSION = hashlib.sha256(_CATALOG).hexdigest()[:12]
_TOKEN = re.compile(r"\{\{t:([^{}]+)\}\}")


def language():
    """Configured language, falling back to the existing French interface."""
    value = os.environ.get("PYOPDS_LANGUAGE", "fr").lower().replace("_", "-").split("-", 1)[0]
    return value if value in ("fr", "en") else "fr"


def translate(message):
    return _TRANSLATIONS.get(message, message) if language() == "en" else message


def render(text):
    """Replace translation markers in trusted static templates, never in user data."""
    return _TOKEN.sub(lambda match: translate(match.group(1)), text)
