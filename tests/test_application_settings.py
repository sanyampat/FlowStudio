import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock, patch
import app_settings as s

class ApplicationSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'application_settings.json'
    def test_safe_defaults(self):
        prefs=s.load(self.path)
        for key in ('auto_engine','start_in_tray','close_to_tray','smart_profiles','gestures','live_dpi','pause_hotkey'):
            self.assertFalse(prefs[key])
        self.assertTrue(prefs['auto_backup'])
    def test_roundtrip(self):
        prefs={**s.DEFAULTS,'auto_engine':True,'active_profile':'Coding','start_in_tray':True}
        s.save(self.path,prefs); self.assertEqual(s.load(self.path),prefs)
        self.assertEqual(json.loads(self.path.read_text())['version'],1)
    def test_missing_keys_filled(self):
        self.path.write_text('{"version":1,"gestures":true}')
        self.assertEqual(s.load(self.path),{**s.DEFAULTS,'gestures':True})
    def test_reject_non_boolean(self):
        for value in (1,'true',None):
            with self.subTest(value=value), self.assertRaises(ValueError): s.save(self.path,{**s.DEFAULTS,'auto_engine':value})
        self.assertFalse(self.path.exists())
    def test_reject_bad_version(self):
        for value in (True,2,'1'):
            with self.subTest(value=value), self.assertRaises(ValueError): s.normalize({'version':value})
    def test_invalid_json_preserved(self):
        self.path.write_text('bad json')
        with self.assertRaises(ValueError): s.load(self.path)
        self.assertEqual(self.path.read_text(),'bad json')
    def test_atomic_failure_preserves_old(self):
        s.save(self.path,s.DEFAULTS)
        original=self.path.read_bytes()
        with patch.object(s.os,'replace',side_effect=OSError('locked')):
            with self.assertRaises(OSError): s.save(self.path,{**s.DEFAULTS,'gestures':True})
        self.assertEqual(self.path.read_bytes(),original); self.assertEqual(list(self.path.parent.iterdir()),[self.path])
    def test_backup_retention_and_raw_bytes(self):
        path=self.path.with_name('profiles.json')
        for i in range(12):
            path.write_bytes(str(i).encode()); dest=s.backup_profiles(path)
            self.assertEqual(dest.read_bytes(),str(i).encode())
        backups=sorted((path.parent/'backups').glob('profiles_*.json'))
        self.assertEqual(len(backups),10); self.assertEqual([p.read_text() for p in backups],list(map(str,range(2,12))))
    def test_backup_retention_with_identical_timestamps(self):
        path=self.path.with_name('profiles.json')
        fixed=datetime(2026,1,1,tzinfo=timezone.utc)
        with patch.object(s,'datetime',wraps=datetime) as clock:
            clock.now.return_value=fixed
            names=[]
            for i in range(12):
                path.write_bytes(str(i).encode())
                names.append(s.backup_profiles(path).name)
        self.assertEqual(names,sorted(names))
        self.assertEqual(len(set(names)),12)
        backups=sorted((path.parent/'backups').glob('profiles_*.json'))
        self.assertEqual([p.read_text() for p in backups],list(map(str,range(2,12))))
    def test_backup_clock_rollback(self):
        path=self.path.with_name('profiles.json'); path.write_bytes(b'old')
        fixed=datetime(2026,1,1,tzinfo=timezone.utc)
        with patch.object(s,'datetime',wraps=datetime) as clock:
            clock.now.return_value=fixed
            old=s.backup_profiles(path)
            clock.now.return_value=fixed-timedelta(days=1)
            path.write_bytes(b'new'); new=s.backup_profiles(path)
        self.assertGreater(new.name,old.name)
        self.assertEqual(new.read_bytes(),b'new')
    def test_backup_missing_file(self): self.assertIsNone(s.backup_profiles(self.path))
    def test_validate_profiles(self):
        value={'Test':{'Side X1':'text hello'}}; parser=Mock()
        self.assertEqual(s.validate_profiles(value,['Side X1'],parser),value); parser.assert_called_once_with('text hello')
    def test_reject_invalid_profile(self):
        for bad in ([],{}, {' ':{}},{'A':[]},{'A':{'Bad':'text hello'}},{'A':{'Side X1':123}}):
            with self.subTest(bad=bad), self.assertRaises(ValueError): s.validate_profiles(bad,['Side X1'],Mock())
    def test_parser_error_propagates(self):
        with self.assertRaises(ValueError): s.validate_profiles({'A':{'Side X1':'invalid'}},['Side X1'],Mock(side_effect=ValueError('bad macro')))
    def test_read_bom(self):
        self.path.write_text('{"A":{"Side X1":"text hello"}}',encoding='utf-8-sig')
        self.assertIn('A',s.read_profiles(self.path,['Side X1'],Mock()))
    def test_startup_command_quotes_paths(self):
        root=self.path.parent/'directory with spaces'; root.mkdir(); exe=root/'python.exe'; exe.touch(); pythonw=root/'pythonw.exe'; pythonw.touch()
        script=root/'main.py'; script.touch(); command=s.startup_command(exe,script,False)
        # Windows can expand 8.3 aliases when resolving paths. Test the
        # canonical paths, preserving the assertions for quoting and arguments.
        self.assertEqual(command,f'"{pythonw.resolve()}" "{script.resolve()}" --autostart')
        frozen=root/'Flow Studio.exe'; frozen.touch()
        self.assertEqual(s.startup_command(frozen,frozen=True),f'"{frozen.resolve()}" --autostart')
    def test_startup_length_limit(self):
        with self.assertRaises(ValueError): s.startup_command(self.path.parent/('a'*265)/'flow.exe',frozen=True)
    def test_registry_write_and_delete(self):
        ctx=Mock(); ctx.__enter__=Mock(return_value='key'); ctx.__exit__=Mock(return_value=False)
        fake=types.SimpleNamespace(HKEY_CURRENT_USER=1,KEY_SET_VALUE=2,REG_SZ=3,OpenKey=Mock(return_value=ctx),CreateKeyEx=Mock(return_value=ctx),SetValueEx=Mock(),DeleteValue=Mock(),QueryValueEx=Mock(return_value=('command',3)))
        with patch.dict(sys.modules,{'winreg':fake}):
            s.write_startup('command'); fake.SetValueEx.assert_called_once_with('key',s.RUN_NAME,0,3,'command')
            self.assertEqual(s.read_startup(),'command'); s.write_startup(None); fake.DeleteValue.assert_called_once_with('key',s.RUN_NAME)
            fake.OpenKey.side_effect=FileNotFoundError; self.assertIsNone(s.read_startup()); s.write_startup(None)
