"""Translation catalog and template references stay consistent across languages."""
import ast
import json
import re
import string
import unittest
from pathlib import Path

from support import PROJECT_ROOT  # noqa: F401


class TestTranslationCatalog(unittest.TestCase):
    def test_template_keys_exist_and_languages_have_matching_parameters(self):
        root = Path(PROJECT_ROOT)
        catalog = json.loads((root / 'controllers/core/translations.json').read_text(encoding='utf-8'))
        marker = re.compile(r'\{\{t:([a-z][a-z0-9_]*)\}\}')
        for path in (root / 'static').rglob('*'):
            if not path.is_file() or path.suffix not in ('.html', '.js', '.xslt') or 'vendor' in path.parts:
                continue
            source = path.read_text(encoding='utf-8')
            for key in marker.findall(source):
                self.assertIn(key, catalog, f'{path}: {key}')
            # Reject prose in markers: source files must reference catalog IDs.
            self.assertEqual(source.count('{{t:'), len(marker.findall(source)), str(path))
        for key, translations in catalog.items():
            self.assertEqual(set(translations), {'en', 'fr'}, key)
            def fields(text):
                return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}
            self.assertEqual(fields(translations['en']), fields(translations['fr']), key)

        for path in (root / 'controllers').rglob('*.py'):
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == 'translate' and node.args
                        and isinstance(node.args[0], ast.Constant)):
                    self.assertIn(node.args[0].value, catalog, f'{path}:{node.lineno}')
