"""Independent macro library. Existing profile format and engine stay unchanged."""
import json
import os
from pathlib import Path
import tempfile

MAX_STEPS = 100
MAX_WAIT = 10000


def split_script(script):
    return [line.strip() for line in script.splitlines() if line.strip()]


def validate_script(script, parser):
    if not isinstance(script, str) or len(script) > 50000:
        raise ValueError('Macro must be text, maximum 50,000 characters.')
    lines = split_script(script)
    if not lines:
        raise ValueError('Add at least one action.')
    parser('\n'.join(lines))
    return '\n'.join(lines)


class Library:
    def __init__(self, path, parser):
        self.path = Path(path)
        self.parser = parser
        self.items = {}
        if self.path.exists():
            data = json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('macros'), dict):
                raise ValueError('Invalid macro library format.')
            for name, script in data['macros'].items():
                self.check_name(name)
                self.items[name] = validate_script(script, self.parser)

    @staticmethod
    def check_name(name):
        if not isinstance(name, str) or not name.strip() or len(name) > 80 or any(ord(c) < 32 for c in name):
            raise ValueError('Enter a macro name of 1–80 characters without control characters.')

    def _commit(self, items):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent, delete=False) as f:
                tmp = Path(f.name)
                json.dump({'version': 1, 'macros': items}, f, indent=2, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
            self.items = items
        finally:
            if tmp is not None and tmp.exists():
                tmp.unlink()

    def save(self, name, script, overwrite=False):
        name = name.strip()
        self.check_name(name)
        if name in self.items and not overwrite:
            raise ValueError('A macro with this name already exists.')
        items = dict(self.items)
        items[name] = validate_script(script, self.parser)
        self._commit(items)

    def delete(self, name):
        items = dict(self.items)
        del items[name]
        self._commit(items)
