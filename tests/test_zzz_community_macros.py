"""Validate gallery syntax without real input or a desktop."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

class CommunityMacros(TestCase):
    def test_all_examples_parse_without_launch(self):
        # Reuse the already-mocked parser; importing core.engine anew during
        # collection can replace the module targeted by other test mocks.
        from test_advanced_macro import parse_macro
        root=Path(__file__).resolve().parents[1]/'community'/'macros'
        files=sorted(root.glob('*.flow'))
        self.assertEqual(len(files),15)
        keys=SimpleNamespace(Key=SimpleNamespace(ctrl='ctrl',shift='shift',cmd='win',tab='tab',enter='enter',media_volume_mute='mute'))
        with patch.dict(parse_macro.__globals__, {'keyboard':keys}):
            for path in files:
                with self.subTest(path=path.name):
                    steps=parse_macro(path.read_text(encoding='utf-8'))
                    self.assertTrue(steps)
                    self.assertFalse(any(k in ('launch','script') for k,_ in steps))
