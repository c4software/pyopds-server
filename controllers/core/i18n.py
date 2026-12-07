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


def translate(key):
    """Look up a stable message ID in the selected language."""
    return _TRANSLATIONS[key][language()]


def render(text, *, javascript=False):
    """Resolve message IDs in trusted templates, never in user data.

    JavaScript markers occur inside string literals; escape the translated value
    for either quote style. HTML and XSLT markers are rendered as markup text.
    """
    def replace(match):
        value = translate(match.group(1))
        if javascript:
            value = (value.replace('\\', '\\\\').replace("'", "\\'")
                     .replace('"', '\\"').replace('\n', '\\n').replace('\r', '\\r'))
        return value
    return _TOKEN.sub(replace, text)
